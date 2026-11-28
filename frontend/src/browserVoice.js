// Kokoro-82M running in the visitor's browser (kokoro-js: WebGPU when available, else WebAssembly).
// Free, no API key, and no load on the server. The model (~90 MB) downloads once and is cached.
import axios from 'axios';

const MODEL = 'onnx-community/Kokoro-82M-v1.0-ONNX';
const VOICE = 'af_heart';
let ttsPromise = null;

function plainText(script) {
  const div = document.createElement('div');
  div.innerHTML = (script || '').replace(/<[^>]+>/g, ' ');
  return (div.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 1500);
}

async function loadTTS() {
  if (!ttsPromise) {
    ttsPromise = (async () => {
      const { KokoroTTS } = await import('kokoro-js');
      const webgpu = typeof navigator !== 'undefined' && 'gpu' in navigator && (await navigator.gpu.requestAdapter().catch(() => null));
      return KokoroTTS.from_pretrained(MODEL, webgpu ? { dtype: 'fp32', device: 'webgpu' } : { dtype: 'q8', device: 'wasm' });
    })().catch((e) => {
      ttsPromise = null;
      throw e;
    });
  }
  return ttsPromise;
}

// Returns a saved audio URL (/static/audio/...), so share links can play it too.
export async function voiceInBrowser(apiUrl, script) {
  const text = plainText(script);
  if (!text) throw new Error('There is no text to read.');
  const tts = await loadTTS();
  const audio = await tts.generate(text, { voice: VOICE });
  const form = new FormData();
  form.append('file', audio.toBlob(), 'voice.wav');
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
