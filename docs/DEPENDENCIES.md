# Dependencies and release operations

The backend lock pins Python packages in backend/requirements.txt. npm ci installs the exact frontend package-lock tree, including integrity hashes. release/sbom.json inventories versions, ecosystem, available license metadata and npm integrity values. Regenerate it with .venv/bin/python scripts/sbom.py. Python wheels are version-pinned, without artifact hashes. Linux, Python 3.12, Node 22+, npm and OpenSSL 3 are host prerequisites. Browser tests use the local Chrome executable and Playwright Core. Hypothesis and Pytest are test dependencies. Release auditing uses pip-audit outside the application environment.

The 0.5 model experiment is optional and isolated in backend/requirements-ml.txt. It pins scikit-learn 1.8.0, NumPy 2.3.5, SciPy 1.16.3, joblib 1.5.2 and threadpoolctl 3.6.0; these are not installed by the application lock and are not imported by the application. The comparison uses sparse TF-IDF and linear classifiers, creates no model file, and runs only by explicit benchmark command. scripts/sbom.py inventories these declared optional packages with scope `optional_ml`, using the pinned BSD-3-Clause license declaration when an optional package is not installed. No trained weights or gated dataset files are included.

The 0.6 semantic interface uses existing Pydantic and httpx application dependencies. No LangGraph package or local-model package is declared or installed. Hosted inference is optional and disabled by default. The Pydantic schemas, mock provider and evidence validation are in the application lock's existing dependency set.

Olostep uses the existing httpx dependency for direct HTTPS requests. It is not a runtime import for basic offline operation and has no SDK dependency. Public refresh remains an owner CLI operation; no Olostep key or credit purchase is configured by the repository.

Version 0.3.0 adds no runtime or development dependencies. The held-out corpus builder, evaluator and stability runner use the Python standard library plus already-locked application/test dependencies. The corpus is synthetic and its generated labels have not received independent human review.

Run scripts/audit with pip-audit on PATH or set PIP_AUDIT to its absolute executable. This maintainer command contacts package advisory services. Runtime simulation needs no network beyond loopback. The original reference and future adapter projects are attributed in docs/ATTRIBUTION.md and excluded from application distributions.

## Official releases

1. Protect the default branch and version tags on GitHub. Require pull requests, an independent approval, passing clean-build, audit and browser checks, resolved conversations and restrictions on force-push, deletion and bypass. Apply reviewer ownership to policy, authorization, dependencies and release scripts. Configure these repository settings with a GitHub administrator.
2. Review release/files.txt, bump VERSION and frontend package version, update both locks and regenerate the SBOM. Review the package list and audit results. Run scripts/clean-build, the browser E2E and property tests. The clean-build directory is printed for inspection.
3. From the reviewed clean build run python3 scripts/release.py stage /new/release/directory --key /private/offline/signing.pem. Use an operator-managed Ed25519 key and keep the private key outside development and evaluation copies. An unsigned stage is for local candidates only. The command refuses an existing output directory.
4. Verify using a trusted verifier outside the bundle: python3 scripts/release.py verify /release/directory --key /trusted/public.pem. The verifier reports missing, extra or changed files and rejects links. Verification without a trusted key only checks consistency. Distribute the public key through a separately authenticated channel. No official key was generated for this implementation.

The signature operation uses OpenSSL pkeyutl with raw Ed25519 input. [OpenSSL pkeyutl documentation](https://docs.openssl.org/3.0/man1/openssl-pkeyutl/)
