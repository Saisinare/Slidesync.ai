import { useId } from 'react';

// Slidesync.ai mark: a presentation slide on a stand, with a voice waveform on it.
export function LogoMark({ size = 32, className = '' }) {
  const id = useId().replace(/:/g, '');
  return (
    <svg className={className} width={size} height={size} viewBox="0 0 64 64" aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id={`ssg${id}`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#FF9A4A" />
          <stop offset=".55" stopColor="#FF5B1F" />
          <stop offset="1" stopColor="#D93A06" />
        </linearGradient>
      </defs>
      <rect width="64" height="64" rx="16" fill={`url(#ssg${id})`} />
      <rect x="11" y="14" width="42" height="29" rx="6" fill="#fff" />
      <rect x="30.5" y="43" width="3" height="5" fill="#fff" />
      <rect x="22" y="47.5" width="20" height="3.5" rx="1.75" fill="#fff" />
      <g fill="#FF5B1F">
        <rect x="18.5" y="25.5" width="3.5" height="6" rx="1.75" />
        <rect x="25" y="21.5" width="3.5" height="14" rx="1.75" />
        <rect x="31.5" y="18.5" width="3.5" height="20" rx="1.75" />
        <rect x="38" y="23" width="3.5" height="11" rx="1.75" />
        <rect x="44.5" y="26.5" width="3.5" height="4" rx="1.75" />
      </g>
    </svg>
  );
}

// Mark + wordmark. `size` is the mark size in px; the text scales with it.
export default function Logo({ size = 30, className = '' }) {
  return (
    <span className={`ss-logo ${className}`} style={{ '--ss-logo': `${size}px` }}>
      <LogoMark size={size} className="ss-logo-mark" />
      <span className="ss-logo-word">slidesync<span className="ss-logo-dot">.ai</span></span>
    </span>
  );
}
