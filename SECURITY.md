# Security policy

## Supported versions

Only the latest release receives fixes. Images are rebuilt automatically when the base image or dependencies receive security updates.

## Reporting a vulnerability

Please report vulnerabilities privately through [GitHub's private vulnerability reporting](https://github.com/scottfridwin/docker-deathpool/security/advisories/new) rather than in a public issue. Include the image version and steps to reproduce.

## Verifying images

Published images have build provenance attestations:

```bash
gh attestation verify oci://ghcr.io/scottfridwin/deathpool:1 --repo scottfridwin/docker-deathpool
```
