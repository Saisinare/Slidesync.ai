// Kokoro-82M running in the visitor's browser (kokoro-js: WebGPU when it works, else WebAssembly).
// Free, no API key, and no load on the server. The model (~90 MB) downloads once and is cached.
// Order of attempts: WebGPU -> WebAssembly -> the server's Kokoro (slow on the free plan).
import axios from 'axios';

const MODEL = 'onnx-community/Kokoro-82M-v1.0-ONNX';
const VOICE = 'af_heart';
const GPU_BROKEN = 'slidesync.webgpu-broken';
const engines = {};   // device -> Promise<KokoroTTS>

function plainText(script) {
  const div = document.createElement('div');
  div.innerHTML = (script || '').replace(/<[^>]+>/g, ' ');
  return (div.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 1500);
}

function withTimeout(promise, ms, what) {
  let timer;
  return Promise.race([
    promise,
    new Promise((_, reject) => { timer = setTimeout(() => reject(new Error(`${what} timed out`)), ms); }),
  ]).finally(() => clearTimeout(timer));
}

async function canUseWebGPU() {
  if (localStorage.getItem(GPU_BROKEN) || !('gpu' in navigator)) return false;
  return !!(await navigator.gpu.requestAdapter().catch(() => null));
}

function load(device) {
  if (!engines[device]) {
    engines[device] = import('kokoro-js')
      .then(({ KokoroTTS }) => KokoroTTS.from_pretrained(MODEL, device === 'webgpu' ? { dtype: 'fp32', device } : { dtype: 'q8', device }))
      .catch((e) => { delete engines[device]; throw e; });
  }
  return engines[device];
}

async function generate(device, text) {
  // Long first wait covers the one-time model download; after that a slide takes seconds.
  const tts = await withTimeout(load(device), 10 * 60 * 1000, 'Loading the voice model');
  // WebGPU is fast when healthy, so a stall there means a lost device: give up sooner.
  const audio = await withTimeout(tts.generate(text, { voice: VOICE }), (device === 'webgpu' ? 90 : 240) * 1000, 'Voice generation');
  return audio.toBlob();
}

// Returns a saved audio URL (/static/audio/...), so share links can play it too.
export async function voiceInBrowser(apiUrl, script) {
  const text = plainText(script);
  if (!text) throw new Error('There is no text to read.');
  let wav;
  if (await canUseWebGPU()) {
    try {
      wav = await generate('webgpu', text);
    } catch (e) {
      console.warn('WebGPU voice failed, switching to WebAssembly:', e);
      localStorage.setItem(GPU_BROKEN, '1');   // a lost GPU device tends to repeat on this machine
      delete engines.webgpu;
    }
  }
  if (!wav) wav = await generate('wasm', text);
  const form = new FormData();
  form.append('file', wav, 'voice.wav');
  const res = await axios.post(`${apiUrl}/audio`, form);
  return res.data.audio_url;
}

// Handy for checking the voice from the console: await slidesyncVoice('/api', 'Hello').
if (typeof window !== 'undefined') window.slidesyncVoice = voiceInBrowser;

// Browser first (fast, free); the server's Kokoro is the fallback (slow on the free plan).
export async function makeVoice(apiUrl, script) {
  try {
    return await voiceInBrowser(apiUrl, script);
  } catch (e) {
    console.warn('In-browser voice unavailable, using the server voice:', e);
    const res = await axios.post(`${apiUrl}/synthesize`, { ssml: script });
    return res.data.audio_url;
  }
}
