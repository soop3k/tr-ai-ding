# Frontend foundation

This directory contains the pinned React/TypeScript foundation for the MVP-0A diagnostic UI.
The AppShell and diagnostic screen begin in A5; this package intentionally has no runtime screen yet.

Use Node.js 22 and run these commands from this directory to verify the locked
dependencies, including development dependencies.

```sh
npm ci --engine-strict --ignore-scripts --include=dev --include=optional
npm ls --all --include=dev --include=optional
npm audit --include=dev --include=optional
```

The lock includes optional packages for other operating systems and CPU
architectures. npm selects the applicable packages during installation.
