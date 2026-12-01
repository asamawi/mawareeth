# Vendored legacy-page assets

Exact versions the Django legacy pages used from CDNs, now served locally so the
legacy Content-Security-Policy can stay same-origin. Each file was downloaded and its
sha384 compared with the `integrity` value that `calc/templates/calc/base.html` carried
before this change; all matched. No library was upgraded or swapped.

| File | Source URL | Verified sha384 (original download) | Edit |
|------|-----------|--------------------------------------|------|
| bootstrap-4.3.1/bootstrap.min.css | https://stackpath.bootstrapcdn.com/bootstrap/4.3.1/css/bootstrap.min.css | ggOyR0iXCbMQv3Xipma34MD+dH/1fQ784/j6cY/iJTQUOhcWr7x9JvoRxT2MZw1T | trailing sourceMappingURL comment removed (map not vendored) |
| bootstrap-4.3.1/bootstrap.min.js | https://stackpath.bootstrapcdn.com/bootstrap/4.3.1/js/bootstrap.min.js | JjSmVgyd0p3pXB1rRibZUAYoIIy6OrQ6VrjIEaFf/nJGzIxFDsf4x0xIM+B07jRM | trailing sourceMappingURL comment removed |
| bootstrap-rtl-4.2.1/bootstrap.min.css | https://cdn.rtlcss.com/bootstrap/v4.2.1/css/bootstrap.min.css | vus3nQHTD+5mpDiZ4rkEPlnkcyTP+49BhJ4wJeJunw06ZAp+wzzeBPUXr42fi8If | trailing sourceMappingURL comment removed |
| bootstrap-rtl-4.2.1/bootstrap.min.js | https://cdn.rtlcss.com/bootstrap/v4.2.1/js/bootstrap.min.js | a9xOd0rz8w0J8zqj1qJic7GPFfyMfoiuDjC9rqXlVOcGO/dmRqzMn34gZYDTel8k | trailing sourceMappingURL comment removed |
| jquery/jquery-3.3.1.slim.min.js | https://code.jquery.com/jquery-3.3.1.slim.min.js | q8i/X+965DzO0rT7abK41JStQIAqVgRVzpbzo5smXKp4YfRvH+8abtTE1Pi6jizo | none (byte-identical) |
| popper/popper-1.14.7.min.js | https://cdnjs.cloudflare.com/ajax/libs/popper.js/1.14.7/umd/popper.min.js | UO2eT0CpHqdSJQ6hJty5KVphtPhzWj9WO1clHTMGa3JDZwrnQq4sF86dIHNDz0W1 | trailing sourceMappingURL comment removed |
| font-awesome-4.7.0/css/font-awesome.min.css | https://stackpath.bootstrapcdn.com/font-awesome/4.7.0/css/font-awesome.min.css | wvfXpqpZZVQGK6TAh5PVlGOfQNHSoD2xbE+QkPxCAFlNEevoEH3Sl0sibVcOQVnN | none (also identical to the npm tarball copy) |
| font-awesome-4.7.0/fonts/* | `npm pack font-awesome@4.7.0` (npm checks the tarball integrity) | n/a | none |

The edited files therefore no longer hash to the values above; the hashes describe the
originals. Bootstrap's other `url()` references are inline `data:` URIs.
Font Awesome's `../fonts/` URLs resolve to `font-awesome-4.7.0/fonts/`.
