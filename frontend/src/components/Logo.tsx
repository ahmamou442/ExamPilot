export function LogoMark({ size = 34 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true" className="logo-mark">
      <rect width="64" height="64" rx="16" fill="var(--primary)" />
      <path d="M14 33 L50 16 L40 49 L31 38 Z" fill="var(--highlight)" />
      <path d="M31 38 L50 16 L26 35 Z" fill="var(--on-primary)" opacity="0.85" />
    </svg>
  );
}
