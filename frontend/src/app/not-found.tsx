import Link from "next/link";

export default function NotFound() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-bg-canvas px-6 text-center">
      <div className="font-mono text-xs uppercase tracking-widest text-accent">404</div>
      <h1 className="mt-2 text-2xl font-semibold tracking-tight text-text-primary">
        Page not found
      </h1>
      <p className="mt-2 max-w-sm text-xs text-text-secondary">
        The link you opened does not exist or may have moved.
      </p>
      <div className="mt-6 flex flex-wrap items-center justify-center gap-2.5">
        <Link
          href="/dashboard"
          className="rounded-md border border-accent/40 bg-accent px-3.5 py-2 text-xs font-medium text-white hover:bg-accent-hover"
        >
          Back to Overview
        </Link>
        <Link
          href="/projects"
          className="rounded-md border border-border-subtle bg-bg-surface px-3.5 py-2 text-xs font-medium text-text-primary hover:bg-bg-hover"
        >
          Open Projects
        </Link>
        <a
          href="https://github.com/arifshekh291172-web/NIRMAANOPS/issues"
          target="_blank"
          rel="noopener noreferrer"
          className="rounded-md border border-border-subtle px-3.5 py-2 text-xs text-text-secondary hover:text-text-primary"
        >
          Report Issue
        </a>
      </div>
    </div>
  );
}
