# Optional extra CA certificates

Some networks intercept HTTPS. The Linux image does not see the Windows certificate store, so `uv sync` can fail with `UnknownIssuer`.

If that happens, export the local trusted roots to `certs/extra-ca.crt` and rebuild. Do not commit that file. A machine that does not intercept TLS does not need it.

The serving process still verifies certificates. This directory is only a trust store for the image build.
