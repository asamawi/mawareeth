#!/usr/bin/env bash
set -Eeuo pipefail
IFS=$'\n\t'
umask 077

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
deploy_dir="$root/deploy"
compose_file="$deploy_dir/compose.yaml"
lock_file="${MAWAREETH_RUNTIME_IMAGE_LOCK:-$deploy_dir/runtime-images.lock}"
runtime_file="${MAWAREETH_RUNTIME_FILE:-/etc/mawareeth/runtime.env}"
manifest_file="${MAWAREETH_RELEASE_MANIFEST:-}"
state_dir="${MAWAREETH_RUNTIME_DIR:-$deploy_dir/runtime}"
routes_dir="$state_dir/routes"
route_file="$routes_dir/active-slot.caddy"
route_seed="$deploy_dir/caddy/active-slot.caddy"
slots_dir="$state_dir/slots"
journal_file="$state_dir/deploy.journal"
deploy_lock_file="$state_dir/deploy.lock"
startup_timeout="${MAWAREETH_RUNTIME_WAIT_TIMEOUT:-300}"
# EDGE_MODE=cloudflare only: the out-of-band Origin certificate directory and
# the repository's public Origin CA roots the deploy verifies the edge against.
origin_tls_dir="${MAWAREETH_ORIGIN_TLS_DIR:-/etc/mawareeth/origin-tls}"
origin_ca_bundle="$deploy_dir/cloudflare-origin-ca.pem"
# ORIGIN_CLIENT_AUTH=require only: the operator's Authenticated Origin Pulls CA,
# which Caddy trusts for client certificates, and the client certificate and
# key uploaded to Cloudflare, which the deploy's edge probes present. All three
# live in the Origin certificate directory and never leave it.
aop_ca_file="$origin_tls_dir/aop-ca.pem"
aop_client_cert="$origin_tls_dir/aop-client.pem"
aop_client_key="$origin_tls_dir/aop-client-key.pem"
# EDGE_MODE=acme mounts this empty directory where cloudflare mounts the
# Origin certificate directory, so the Compose model is the same in both.
edge_placeholder_dir="$state_dir/edge-tls"
project=mawareeth
postgres_major=17
APP_IMAGE=''
APP_COMMIT=''
APP_SNAPSHOT=''
APP_BLUE_IMAGE=''
APP_GREEN_IMAGE=''
ROUTES_DIR=''

runtime_saved_traps=''
runtime_pending_signal=''

die() { printf 'runtime: %s\n' "$*" >&2; exit 2; }
info() { printf 'runtime: %s\n' "$*" >&2; }
require_command() { command -v "$1" >/dev/null 2>&1 || die "required command is unavailable: $1"; }
safe_path() { [[ "$1" == /* && "$1" != *$'\n'* ]] || die "$2 must be an absolute path"; }

file_metadata() {
  local path="$1" expected_mode="$2" description="$3" metadata
  [[ -f "$path" && ! -L "$path" ]] || die "$description must be a regular non-symlink file"
  metadata="$(stat -c '%u:%g:%a' "$path" 2>/dev/null)" || die "cannot inspect $description"
  [[ "$metadata" == "0:0:$expected_mode" ]] || die "$description must be owned by root:root with mode $expected_mode"
}

# Optional application keys, appended to the app snapshot in this order when
# present. Absent keys leave the snapshot (and its hash) unchanged.
optional_app_keys=(SITE_ID FACEBOOK_KEY FACEBOOK_SECRET LINKEDIN_KEY LINKEDIN_SECRET SNAPSHOT_WRITE_VERSION SNAPSHOT_WRITE_EXTENDED SUPPORT_INBOUND_SECRETS PUBLIC_API_ENABLED PUBLIC_API_FREE_PER_IP_PER_HOUR)
# Optional edge keys. They configure Caddy only and never enter the app
# snapshot, so they leave its content and hash unchanged.
optional_edge_keys=(EDGE_MODE REDIRECT_DOMAIN ORIGIN_CLIENT_AUTH)
# Keys every runtime.env must carry. Together with optional_app_keys and
# optional_edge_keys this is the complete allow-list.
required_runtime_keys=(APP_IMAGE_REPOSITORY BREVO_SMTP_KEY BREVO_SMTP_LOGIN DJANGO_KEY DOMAIN POSTGRES_DB POSTGRES_PASSWORD POSTGRES_USER SUPPORT_REPLY_DOMAIN)

load_raw_env() {
  local file="$1" line key value
  declare -gA runtime_values=()
  while IFS= read -r line || [[ -n "$line" ]]; do
    [[ -n "$line" ]] || die 'runtime file contains a blank line'
    [[ "$line" != *$'\r'* && "$line" != [[:space:]]* && "$line" != *[[:space:]] ]] || die 'runtime file contains whitespace'
    [[ "$line" =~ ^([A-Z][A-Z0-9_]*)=(.*)$ ]] || die 'runtime file must contain raw KEY=VALUE lines'
    key="${BASH_REMATCH[1]}"; value="${BASH_REMATCH[2]}"
    [[ -z "${runtime_values[$key]+x}" ]] || die "runtime file contains duplicate key: $key"
    [[ -n "$value" ]] || die "runtime value is empty: $key"
    runtime_values[$key]="$value"
  done < "$file"
  local -A allowed=()
  for key in "${required_runtime_keys[@]}" "${optional_app_keys[@]}" "${optional_edge_keys[@]}"; do allowed[$key]=1; done
  for key in "${!runtime_values[@]}"; do [[ -n "${allowed[$key]:-}" ]] || die "runtime file contains unsupported key: $key"; done
  for key in "${required_runtime_keys[@]}"; do
    [[ -n "${runtime_values[$key]:-}" ]] || die "runtime file is missing required key: $key"
  done
}

validate_values() {
  local key
  for key in "${!runtime_values[@]}"; do
    [[ "${runtime_values[$key]}" != *[$'\001'-$'\037'$'\177']* ]] || die "runtime value contains a control character: $key"
  done
  validate_hostname "${runtime_values[DOMAIN]}" DOMAIN lowercase
  validate_hostname "${runtime_values[SUPPORT_REPLY_DOMAIN]}" SUPPORT_REPLY_DOMAIN lowercase
  [[ "${runtime_values[APP_IMAGE_REPOSITORY]}" =~ ^ghcr\.io/[a-z0-9]+([._-][a-z0-9]+)*/[a-z0-9]+([._-][a-z0-9]+)*$ ]] || die 'APP_IMAGE_REPOSITORY must be a canonical lowercase GHCR repository'
  [[ "${runtime_values[POSTGRES_DB]}" =~ ^[a-z_][a-z0-9_]{0,62}$ ]] || die 'POSTGRES_DB is invalid'
  [[ "${runtime_values[POSTGRES_USER]}" =~ ^[a-z_][a-z0-9_]{0,62}$ ]] || die 'POSTGRES_USER is invalid'
  [[ "${runtime_values[POSTGRES_PASSWORD]}" =~ ^[A-Za-z0-9._~-]{20,128}$ ]] || die 'POSTGRES_PASSWORD must be 20-128 URL-safe unreserved characters'
  ((${#runtime_values[DJANGO_KEY]} >= 32)) || die 'DJANGO_KEY must contain at least 32 characters'
  [[ "${runtime_values[BREVO_SMTP_LOGIN]}" =~ ^[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+$ ]] || die 'BREVO_SMTP_LOGIN must look like login@smtp-brevo.com'
  validate_optional_values
  validate_edge_values
}

# edge_mode prints the validated edge mode; an absent EDGE_MODE means acme.
edge_mode() { printf '%s\n' "${runtime_values[EDGE_MODE]:-acme}"; }

# origin_client_auth_required succeeds when the validated runtime requires
# Authenticated Origin Pulls client certificates (ORIGIN_CLIENT_AUTH=require,
# cloudflare mode only). deploy/release.sh uses it to present the client
# certificate on its edge probes.
origin_client_auth_required() { [[ "${runtime_values[ORIGIN_CLIENT_AUTH]:-off}" == require ]]; }

# compose_edge_mode prints the EDGE_MODE that Compose passes to Caddy, which
# names the snippet directory deploy/Caddyfile imports. ORIGIN_CLIENT_AUTH=require
# is folded into that name (cloudflare-aop) instead of a new Compose variable: a
# new Caddy environment entry would change Caddy's Compose config hash on every
# host, so release.sh would refuse the running Caddy as stale even with client
# auth off. With the folding, the hash changes only when an operator turns
# client auth on or off, together with deploy/runtime.sh up.
compose_edge_mode() {
  if origin_client_auth_required; then printf 'cloudflare-aop\n'; else edge_mode; fi
}

# acme: Caddy obtains a certificate for DOMAIN alone. cloudflare: Caddy serves
# DOMAIN and REDIRECT_DOMAIN with the Origin certificate and redirects
# REDIRECT_DOMAIN to DOMAIN. acme cannot pre-issue a certificate for a second
# name before DNS reaches the host, so REDIRECT_DOMAIN is cloudflare-only.
validate_edge_values() {
  case "$(edge_mode)" in
    acme)
      [[ -z "${runtime_values[REDIRECT_DOMAIN]+x}" ]] || die 'REDIRECT_DOMAIN is supported only with EDGE_MODE=cloudflare' ;;
    cloudflare)
      [[ -n "${runtime_values[REDIRECT_DOMAIN]+x}" ]] || die 'REDIRECT_DOMAIN is required with EDGE_MODE=cloudflare'
      validate_hostname "${runtime_values[REDIRECT_DOMAIN]}" REDIRECT_DOMAIN lowercase
      [[ "${runtime_values[REDIRECT_DOMAIN]}" != "${runtime_values[DOMAIN]}" ]] || die 'REDIRECT_DOMAIN must differ from DOMAIN' ;;
    *) die 'EDGE_MODE must be acme or cloudflare' ;;
  esac
  # ORIGIN_CLIENT_AUTH: off (the default) or require. Cloudflare-only, like
  # REDIRECT_DOMAIN, because only the Cloudflare edge presents the client
  # certificate.
  [[ -n "${runtime_values[ORIGIN_CLIENT_AUTH]+x}" ]] || return 0
  case "${runtime_values[ORIGIN_CLIENT_AUTH]}" in
    off|require) ;;
    *) die 'ORIGIN_CLIENT_AUTH must be off or require' ;;
  esac
  [[ "$(edge_mode)" == cloudflare ]] || die 'ORIGIN_CLIENT_AUTH is supported only with EDGE_MODE=cloudflare'
}

# validate_origin_tls checks, in cloudflare mode, the out-of-band Origin
# certificate and key and the repository's Origin CA roots. Errors name paths,
# never contents.
validate_origin_tls() {
  [[ "$(edge_mode)" == cloudflare ]] || return 0
  local metadata
  safe_path "$origin_tls_dir" MAWAREETH_ORIGIN_TLS_DIR
  [[ -d "$origin_tls_dir" && ! -L "$origin_tls_dir" ]] || die "origin TLS directory $origin_tls_dir must be a directory, not a symlink"
  metadata="$(stat -c '%u:%g:%a' "$origin_tls_dir" 2>/dev/null)" || die "cannot inspect origin TLS directory $origin_tls_dir"
  [[ "$metadata" == 0:0:700 ]] || die "origin TLS directory $origin_tls_dir must be owned by root:root with mode 0700"
  [[ -f "$origin_tls_dir/cert.pem" && ! -L "$origin_tls_dir/cert.pem" && -s "$origin_tls_dir/cert.pem" ]] \
    || die "origin certificate $origin_tls_dir/cert.pem must be a non-empty regular non-symlink file"
  metadata="$(stat -c '%u:%g:%a' "$origin_tls_dir/cert.pem" 2>/dev/null)" || die "cannot inspect origin certificate $origin_tls_dir/cert.pem"
  [[ "$metadata" == 0:0:600 || "$metadata" == 0:0:644 ]] || die "origin certificate $origin_tls_dir/cert.pem must be owned by root:root with mode 0600 or 0644"
  file_metadata "$origin_tls_dir/key.pem" 600 "origin key $origin_tls_dir/key.pem"
  [[ -s "$origin_tls_dir/key.pem" ]] || die "origin key $origin_tls_dir/key.pem must not be empty"
  [[ -f "$origin_ca_bundle" && ! -L "$origin_ca_bundle" && -s "$origin_ca_bundle" ]] \
    || die "Origin CA bundle $origin_ca_bundle is missing; restore it from the deployment bundle"
  validate_origin_content
  validate_aop_files
}

# origin_file DESCRIPTION PATH MODE... checks that PATH is a non-empty,
# root-owned regular non-symlink file with one of the MODEs.
origin_file() {
  local description="$1" path="$2" metadata mode allowed=''; shift 2
  [[ -f "$path" && ! -L "$path" && -s "$path" ]] || die "$description $path must be a non-empty regular non-symlink file"
  metadata="$(stat -c '%u:%g:%a' "$path" 2>/dev/null)" || die "cannot inspect $description $path"
  for mode in "$@"; do
    [[ "$metadata" != "0:0:$mode" ]] || return 0
    allowed+="${allowed:+ or }$mode"
  done
  die "$description $path must be owned by root:root with mode $allowed"
}

# aop_certificates LABEL PATH checks every PEM certificate block in PATH (an
# AOP CA bundle may hold several CAs during a CA rotation): each must parse and
# be unexpired, and one expiring within 30 days is reported. Text outside the
# blocks is ignored, as Caddy's PEM loader ignores it. Certificates are public;
# they reach openssl on stdin.
aop_certificates() {
  local label="$1" path="$2" line block='' inside=0 count=0 name
  while IFS= read -r line || [[ -n "$line" ]]; do
    line="${line%$'\r'}"
    if ((inside)); then
      block+="$line"$'\n'
      [[ "$line" == '-----END CERTIFICATE-----' ]] || continue
      inside=0; count=$((count + 1)); name="$label $path"
      ((count == 1)) || name="$label $path (certificate $count)"
      printf '%s' "$block" | openssl x509 -noout >/dev/null 2>&1 || die "$name is not a PEM X.509 certificate"
      printf '%s' "$block" | openssl x509 -noout -checkend 0 >/dev/null 2>&1 || die "$name has expired"
      printf '%s' "$block" | openssl x509 -noout -checkend 2592000 >/dev/null 2>&1 \
        || info "WARNING: $name expires within 30 days; rotate it (see deploy/README.md, Authenticated Origin Pulls)"
    elif [[ "$line" == '-----BEGIN CERTIFICATE-----' ]]; then
      inside=1; block="$line"$'\n'
    fi
  done < "$path"
  ((inside == 0)) || die "$label $path has an unterminated certificate block"
  ((count > 0)) || die "$label $path is not a PEM X.509 certificate"
}

# validate_aop_files checks, with ORIGIN_CLIENT_AUTH=require, the Authenticated
# Origin Pulls CA, client certificate and client key: root-only files whose
# certificates all parse and are unexpired, where the client certificate
# verifies against the CA for client authentication and matches the key. The
# CA's private key and serial files must stay off the host. Otherwise the
# directory's AOP files are ignored. Errors name paths, never contents.
validate_aop_files() {
  origin_client_auth_required || return 0
  local ca_label='Authenticated Origin Pulls CA' cert_label='Authenticated Origin Pulls client certificate'
  local key_label='Authenticated Origin Pulls client key' path help verdict cert_public key_public
  for path in "$origin_tls_dir/aop-ca-key.pem" "$origin_tls_dir"/*.srl; do
    [[ -e "$path" || -L "$path" ]] || continue
    die "$path must not be on the host: the Authenticated Origin Pulls CA key and serial files stay offline (see deploy/README.md)"
  done
  origin_file "$ca_label" "$aop_ca_file" 600 644
  origin_file "$cert_label" "$aop_client_cert" 600 644
  origin_file "$key_label" "$aop_client_key" 600
  aop_certificates "$ca_label" "$aop_ca_file"
  aop_certificates "$cert_label" "$aop_client_cert"
  # -no-CAstore exists from OpenSSL 3.0 on; without it the verdict below would
  # be a misleading refusal.
  help="$(openssl verify -help </dev/null 2>&1)" || true
  [[ "$help" == *-no-CAstore* ]] || die 'ORIGIN_CLIENT_AUTH=require needs OpenSSL 3 or newer (openssl verify -no-CAstore) to check the client certificate'
  # Trust only aop-ca.pem, never the system stores, as Caddy's trust pool does.
  verdict="$(openssl verify -no-CApath -no-CAstore -CAfile "$aop_ca_file" -purpose sslclient "$aop_client_cert" </dev/null 2>/dev/null)" || verdict=''
  [[ "$verdict" == *': OK' ]] || die "$cert_label $aop_client_cert does not verify against $aop_ca_file for client authentication"
  cert_public="$(openssl x509 -in "$aop_client_cert" -noout -pubkey </dev/null 2>/dev/null)" \
    || die "cannot read the public key of $cert_label $aop_client_cert"
  key_public="$(openssl pkey -in "$aop_client_key" -passin pass: -pubout </dev/null 2>/dev/null)" \
    || die "$key_label $aop_client_key is not a readable unencrypted private key"
  [[ -n "$cert_public" && "$cert_public" == "$key_public" ]] || die "$key_label $aop_client_key does not match $cert_label $aop_client_cert"
}

# validate_origin_content checks with openssl that the Origin certificate
# parses, is unexpired, covers DOMAIN and REDIRECT_DOMAIN, and matches the key.
# Public keys are compared in memory; nothing from either file is printed.
validate_origin_content() {
  local cert="$origin_tls_dir/cert.pem" key="$origin_tls_dir/key.pem" key_name cert_public key_public match
  require_command openssl
  openssl x509 -in "$cert" -noout </dev/null >/dev/null 2>&1 || die "origin certificate $cert is not a PEM X.509 certificate"
  openssl x509 -in "$cert" -noout -checkend 0 </dev/null >/dev/null 2>&1 || die "origin certificate $cert has expired"
  for key_name in DOMAIN REDIRECT_DOMAIN; do
    # Older OpenSSL releases exit 0 on a mismatch, so read the verdict.
    match="$(openssl x509 -in "$cert" -noout -checkhost "${runtime_values[$key_name]}" </dev/null 2>/dev/null)" || true
    [[ "$match" == *' does match certificate'* ]] || die "origin certificate $cert does not cover $key_name"
  done
  cert_public="$(openssl x509 -in "$cert" -noout -pubkey </dev/null 2>/dev/null)" || die "cannot read the public key of origin certificate $cert"
  key_public="$(openssl pkey -in "$key" -passin pass: -pubout </dev/null 2>/dev/null)" || die "origin key $key is not a readable unencrypted private key"
  [[ -n "$cert_public" && "$cert_public" == "$key_public" ]] || die "origin key $key does not match origin certificate $cert"
}

# edge_tls_source prints the host directory Compose mounts at
# /etc/caddy/origin-tls.
edge_tls_source() {
  if [[ "$(edge_mode)" == cloudflare ]]; then printf '%s\n' "$origin_tls_dir"; else printf '%s\n' "$edge_placeholder_dir"; fi
}

# ensure_edge_placeholder create|existing validates, in acme mode, the empty
# placeholder mounted in place of the Origin certificate directory, creating it
# only in create mode. Docker creates a missing bind source as root 0755 when
# Caddy starts, so that mode is accepted too.
ensure_edge_placeholder() {
  [[ "$(edge_mode)" == acme ]] || return 0
  local path="$edge_placeholder_dir" metadata entries
  if [[ -e "$path" || -L "$path" ]]; then
    [[ -d "$path" && ! -L "$path" ]] || die "runtime state path ${path##*/} must be a directory"
    metadata="$(stat -c '%u:%g:%a' "$path")" || die "cannot inspect runtime state directory ${path##*/}"
    [[ "$metadata" == 0:0:700 || "$metadata" == 0:0:755 ]] \
      || die "runtime state directory ${path##*/} must be owned by root:root with mode 0700 (or 0755, as Docker creates it)"
    entries="$(find "$path" -mindepth 1 -print -quit)" || die "cannot inspect runtime state directory ${path##*/}"
    [[ -z "$entries" ]] || die "runtime state directory ${path##*/} must be empty with EDGE_MODE=acme"
  elif [[ "$1" == create ]]; then
    install -d -o root -g root -m 0700 "$path" || die "could not create runtime state directory ${path##*/}"
  fi
}

# Error messages name only the key, never the value.
validate_optional_values() {
  local provider key
  [[ -z "${runtime_values[SITE_ID]+x}" || "${runtime_values[SITE_ID]}" =~ ^[1-9][0-9]{0,9}$ ]] || die 'SITE_ID must be a positive integer without leading zeros'
  # Django's Site.id is a PostgreSQL integer.
  [[ -z "${runtime_values[SITE_ID]+x}" ]] || ((10#${runtime_values[SITE_ID]} <= 2147483647)) || die 'SITE_ID must be at most 2147483647'
  [[ -z "${runtime_values[FACEBOOK_KEY]+x}" || "${runtime_values[FACEBOOK_KEY]}" =~ ^[0-9]{1,32}$ ]] || die 'FACEBOOK_KEY must be 1-32 digits'
  # The Saved-case snapshot schema the app writes; release_check refuses one the rollback slot cannot read.
  [[ -z "${runtime_values[SNAPSHOT_WRITE_VERSION]+x}" || "${runtime_values[SNAPSHOT_WRITE_VERSION]}" =~ ^[12]$ ]] || die 'SNAPSHOT_WRITE_VERSION must be 1 or 2'
  # 1 lets a save carry content outside the pre-Epic-14 baseline; set it only once the rollback slot advertises it.
  [[ -z "${runtime_values[SNAPSHOT_WRITE_EXTENDED]+x}" || "${runtime_values[SNAPSHOT_WRITE_EXTENDED]}" =~ ^[01]$ ]] || die 'SNAPSHOT_WRITE_EXTENDED must be 0 or 1'
  # The public API switch and its free limit of requests an hour for each client IP address.
  [[ -z "${runtime_values[PUBLIC_API_ENABLED]+x}" || "${runtime_values[PUBLIC_API_ENABLED]}" =~ ^(True|False)$ ]] || die 'PUBLIC_API_ENABLED must be True or False'
  [[ -z "${runtime_values[PUBLIC_API_FREE_PER_IP_PER_HOUR]+x}" || "${runtime_values[PUBLIC_API_FREE_PER_IP_PER_HOUR]}" =~ ^[1-9][0-9]{0,5}$ ]] || die 'PUBLIC_API_FREE_PER_IP_PER_HOUR must be 1 to 6 digits without leading zeros'
  # Brevo inbound webhook path secrets: at most two (current and previous), each 32-128 URL-safe characters.
  if [[ -n "${runtime_values[SUPPORT_INBOUND_SECRETS]+x}" ]]; then
    local -a inbound_secrets=()
    IFS=',' read -r -a inbound_secrets <<< "${runtime_values[SUPPORT_INBOUND_SECRETS]}"
    ((${#inbound_secrets[@]} <= 2)) || die 'SUPPORT_INBOUND_SECRETS must hold at most 2 secrets'
    for key in "${inbound_secrets[@]}"; do
      [[ "$key" =~ ^[A-Za-z0-9_-]{32,128}$ ]] || die 'SUPPORT_INBOUND_SECRETS entries must be 32-128 characters from A-Z a-z 0-9 _ -'
    done
  fi
  for key in FACEBOOK_SECRET LINKEDIN_KEY LINKEDIN_SECRET; do
    # The raw format only rejects edge whitespace; credentials never contain any.
    [[ -z "${runtime_values[$key]+x}" ]] || { ((${#runtime_values[$key]} <= 256)) && [[ "${runtime_values[$key]}" != *[[:space:]]* ]]; } \
      || die "$key must be at most 256 characters without whitespace"
  done
  for provider in FACEBOOK LINKEDIN; do
    [[ "${runtime_values[${provider}_KEY]+x}" == "${runtime_values[${provider}_SECRET]+x}" ]] \
      || die "${provider}_KEY and ${provider}_SECRET must both be set or both be absent"
  done
}

validate_hostname() {
  local value="$1" description="$2" case_rule="$3" label remainder
  ((${#value} <= 253)) || die "$description exceeds the DNS hostname length limit"
  [[ "$value" == *.* && "$value" != .* && "$value" != *. && "$value" != *..* ]] || die "$description must be a DNS hostname"
  [[ "$case_rule" != lowercase || "$value" != *[A-Z]* ]] || die "$description must be lowercase"
  remainder="$value"
  while :; do
    label="${remainder%%.*}"
    ((${#label} <= 63)) || die "$description contains an overlong DNS label"
    [[ "$label" =~ ^[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?$ ]] || die "$description contains an invalid DNS label"
    [[ "$remainder" == *.* ]] || break
    remainder="${remainder#*.}"
  done
}

load_lock() {
  local line key value
  declare -gA locked=()
  while IFS= read -r line || [[ -n "$line" ]]; do
    [[ "$line" =~ ^(CADDY_IMAGE|POSTGRES_IMAGE|RESTIC_IMAGE)=([^[:space:]]+)$ ]] || die 'runtime image lock is malformed'
    key="${BASH_REMATCH[1]}"; value="${BASH_REMATCH[2]}"
    [[ -z "${locked[$key]+x}" ]] || die "runtime image lock contains duplicate key: $key"
    locked[$key]="$value"
  done < "$lock_file"
  [[ "${locked[CADDY_IMAGE]:-}" == 'docker.io/library/caddy:2.11.4@sha256:0c994536bddb66445885237f1a5dcc1916bccea922661c76b4e9fc24061f9b52' ]] || die 'Caddy image is outside the allowlist'
  [[ "${locked[POSTGRES_IMAGE]:-}" == 'docker.io/library/postgres:17.11@sha256:2d2b8998d31037bf721cfdf764d76ba74171b4fab3431b7f72c27c56ddbdf9e3' ]] || die 'PostgreSQL image is outside the allowlist'
  # Optional: only deploy/backup.sh runs Restic, and it requires the entry.
  [[ -z "${locked[RESTIC_IMAGE]+x}" || "${locked[RESTIC_IMAGE]}" == 'docker.io/restic/restic:0.18.1@sha256:39d9072fb5651c80d75c7a811612eb60b4c06b32ffe87c2e9f3c7222e1797e76' ]] || die 'Restic image is outside the allowlist'
}

validate_manifest() {
  safe_path "$manifest_file" MAWAREETH_RELEASE_MANIFEST
  file_metadata "$manifest_file" 600 'release manifest'
  local values
  values="$(python3 - "$manifest_file" "${runtime_values[APP_IMAGE_REPOSITORY]}" "$deploy_dir" <<'PY'
import json
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[3])
from release_manifest import ManifestError, _reject_duplicate_keys, validate_manifest

try:
    raw = Path(sys.argv[1]).read_bytes()
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=_reject_duplicate_keys)
    validate_manifest(value, expected_repository=sys.argv[2])
except (OSError, UnicodeDecodeError, json.JSONDecodeError, ManifestError):
    raise SystemExit(2)
print(value["application"]["image"])
print(value["deployment_bundle"]["git_sha"])
PY
)" || die 'release manifest validation failed'
  values="${values//$'\r'/}"
  APP_IMAGE="${values%%$'\n'*}"
  local bundle_sha="${values#*$'\n'}" current_sha
  current_sha="$(git -C "$root" rev-parse HEAD 2>/dev/null)" || die 'deployment bundle must be a Git checkout'
  [[ "$bundle_sha" == "$current_sha" ]] || die 'release manifest deployment bundle does not match this checkout'
  # The manifest validator guarantees release.commit_sha equals the bundle SHA.
  APP_COMMIT="$bundle_sha"
}

validate_image() {
  local image="$1" image_id repo_digests tagged_repository repository expected short
  image_id="$(docker image inspect --format '{{.Id}}' "$image" 2>/dev/null)" || die 'a required digest-pinned image is not available locally'
  [[ "$image_id" =~ ^sha256:[0-9a-f]{64}$ ]] || die 'image inspection returned an invalid immutable ID'
  repo_digests="$(docker image inspect --format '{{join .RepoDigests "\n"}}' "$image" 2>/dev/null)" || die 'image repository metadata could not be inspected'
  tagged_repository="${image%@*}"
  repository="${tagged_repository%:*}"
  [[ "${tagged_repository##*/}" == *:* ]] || repository="$tagged_repository"
  expected="$repository@${image##*@}"
  # Docker Engine reports Docker Hub repositories in short form: docker.io/library/postgres
  # as postgres and docker.io/restic/restic as restic/restic. The digest must still match.
  short="$expected"
  case "$repository" in
    docker.io/library/*) short="${expected#docker.io/library/}" ;;
    docker.io/*) short="${expected#docker.io/}" ;;
  esac
  grep -Fxq -e "$expected" -e "$short" <<<"$repo_digests" || die "local image metadata does not contain requested repository digest"
}

volume_spec() {
  case "$1" in
    mawareeth-postgres-data) printf '%s\n' postgres ;;
    mawareeth-caddy-data) printf '%s\n' caddy-data ;;
    mawareeth-caddy-config) printf '%s\n' caddy-config ;;
    *) return 1 ;;
  esac
}

validate_existing_volume() {
  local name="$1" role="$2" labels mountpoint pg_version
  labels="$(docker volume inspect --format '{{index .Labels "com.mawareeth.owner"}} {{index .Labels "com.mawareeth.role"}}' "$name" 2>/dev/null)" || die "cannot inspect existing volume $name"
  [[ "$labels" == "mawareeth $role" ]] || die "existing volume $name has foreign ownership or role labels"
  if [[ "$role" == postgres ]]; then
    mountpoint="$(docker volume inspect --format '{{.Mountpoint}}' "$name" 2>/dev/null)" || die 'cannot inspect PostgreSQL volume mountpoint'
    [[ "$mountpoint" == /* ]] || die 'PostgreSQL volume mountpoint metadata is invalid'
    pg_version="$(docker run --rm -v "$name:/var/lib/postgresql/data:ro" --entrypoint sh "${locked[POSTGRES_IMAGE]}" -c 'test ! -e /var/lib/postgresql/data/PG_VERSION || cat /var/lib/postgresql/data/PG_VERSION' 2>/dev/null)" || die 'cannot inspect PostgreSQL PG_VERSION'
    [[ -z "$pg_version" || "$pg_version" == "$postgres_major" ]] || die "PostgreSQL volume major version is incompatible"
  fi
}

volume_exists() {
  local name="$1" matches
  matches="$(docker volume ls --quiet --filter "name=^${name}$" 2>/dev/null)" || die "cannot enumerate Docker volumes while checking $name"
  [[ -z "$matches" ]] && return 1
  [[ "$matches" == "$name" ]] || die "Docker volume lookup returned unexpected metadata for $name"
}

prepare_volumes() {
  local name role
  for name in mawareeth-postgres-data mawareeth-caddy-data mawareeth-caddy-config; do
    role="$(volume_spec "$name")"
    if volume_exists "$name"; then
      validate_existing_volume "$name" "$role"
    fi
  done
  for name in mawareeth-postgres-data mawareeth-caddy-data mawareeth-caddy-config; do
    role="$(volume_spec "$name")"
    if ! volume_exists "$name"; then
      docker volume create --label com.mawareeth.owner=mawareeth --label "com.mawareeth.role=$role" "$name" >/dev/null || die "could not create volume $name"
    fi
    validate_existing_volume "$name" "$role"
  done
}

snapshot_content() {
  printf '%s\n' "DJANGO_ENV=production
DJANGO_DEBUG=False
DJANGO_KEY=${runtime_values[DJANGO_KEY]}
DJANGO_ALLOWED_HOSTS=${runtime_values[DOMAIN]}
DJANGO_CSRF_TRUSTED_ORIGINS=https://${runtime_values[DOMAIN]}
DATABASE_URL=postgresql://${runtime_values[POSTGRES_USER]}:${runtime_values[POSTGRES_PASSWORD]}@postgres:5432/${runtime_values[POSTGRES_DB]}
DATABASE_SSL_MODE=disable
BREVO_SMTP_KEY=${runtime_values[BREVO_SMTP_KEY]}
BREVO_SMTP_LOGIN=${runtime_values[BREVO_SMTP_LOGIN]}
SUPPORT_REPLY_DOMAIN=${runtime_values[SUPPORT_REPLY_DOMAIN]}"
  local key
  for key in "${optional_app_keys[@]}"; do
    [[ -z "${runtime_values[$key]+x}" ]] || printf '%s=%s\n' "$key" "${runtime_values[$key]}"
  done
}

# snapshot_hash prints the content address of the current snapshot and fails
# rather than hashing empty output when the content cannot be rendered.
snapshot_hash() {
  local content hash
  content="$(snapshot_content)" || return 1
  [[ -n "$content" ]] || return 1
  hash="$(printf '%s\n' "$content" | sha256sum | awk '{print $1}')" || return 1
  [[ "$hash" =~ ^[0-9a-f]{64}$ ]] || return 1
  printf '%s\n' "$hash"
}

# ensure_state_dir [create|existing] validates the root-only state directory,
# creating it only in create mode.
ensure_state_dir() {
  if [[ -e "$state_dir" || -L "$state_dir" ]]; then
    [[ -d "$state_dir" && ! -L "$state_dir" ]] || die 'runtime state path must be a directory'
    [[ "$(stat -c '%u:%g:%a' "$state_dir")" == '0:0:700' ]] || die 'runtime state directory must be root:root mode 0700'
  elif [[ "${1:-create}" == create ]]; then
    install -d -o root -g root -m 0700 "$state_dir" || die 'could not create runtime state directory'
  else
    die 'runtime state directory is missing; run deploy/runtime.sh prepare first'
  fi
}

# use_existing_snapshot sets APP_SNAPSHOT to the already published snapshot for
# the current configuration without creating one.
use_existing_snapshot() {
  local hash target
  hash="$(snapshot_hash)" || die 'cannot hash the runtime configuration'
  target="$state_dir/$hash.snapshot.env"
  [[ -e "$target" || -L "$target" ]] || die 'no runtime snapshot exists for the current configuration; run deploy/runtime.sh prepare first'
  file_metadata "$target" 600 'runtime snapshot'
  [[ "$(sha256sum "$target" | awk '{print $1}')" == "$hash" ]] || die 'existing runtime snapshot content drifted'
  APP_SNAPSHOT="$target"
}

# runtime_defer_signals and runtime_release_signals bracket each window that
# holds a secret-bearing temporary file. INT/TERM/HUP arriving inside it are
# recorded instead of acted on; Bash runs a trap only after the foreground
# subshell finishes, and that subshell (which resets caught traps to the
# default) dies on the signal, so the parent always removes the file first.
# The release then restores the caller's traps (release.sh sources this file)
# and re-raises the signal. Signals ignored when the window opens stay ignored.
# Windows must not nest: one saved-trap slot serves the whole process.
runtime_defer_signals() {
  runtime_saved_traps="$(trap -p INT TERM HUP)"; runtime_pending_signal=''
  local sig
  for sig in INT TERM HUP; do
    [[ "$(trap -p "$sig")" == "trap -- '' SIG$sig" ]] && continue
    # The first pending signal wins.
    # shellcheck disable=SC2064 # expand $sig now
    trap "[[ -n \"\$runtime_pending_signal\" ]] || runtime_pending_signal=$sig" "$sig"
  done
}

# Restore the caller's traps before resetting the rest, so no signal ever
# meets the default disposition between the two steps.
runtime_release_signals() {
  local sig
  eval "$runtime_saved_traps"
  for sig in INT TERM HUP; do
    [[ $'\n'"$runtime_saved_traps"$'\n' == *" SIG$sig"$'\n'* ]] || trap - "$sig"
  done
  [[ -z "$runtime_pending_signal" ]] || kill -s "$runtime_pending_signal" "$BASHPID"
}

write_snapshot() {
  local content hash target temporary status
  content="$(snapshot_content)"
  hash="$(printf '%s\n' "$content" | sha256sum | awk '{print $1}')"
  target="$state_dir/$hash.snapshot.env"
  ensure_state_dir create
  if [[ -e "$target" ]]; then
    file_metadata "$target" 600 'existing runtime snapshot'
    [[ "$(sha256sum "$target" | awk '{print $1}')" == "$hash" ]] || die 'existing runtime snapshot content drifted'
  else
    runtime_defer_signals
    temporary="$(mktemp "$state_dir/.snapshot.XXXXXX")" || { runtime_release_signals; die 'could not allocate atomic snapshot'; }
    # A subshell, because die exits past RETURN traps; the parent always
    # removes the secret-bearing temporary file.
    set +e
    (
      set -e
      printf '%s\n' "$content" > "$temporary"
      { chown root:root "$temporary" && chmod 0600 "$temporary"; } || die 'could not protect runtime snapshot'
      [[ "$(sha256sum "$temporary" | awk '{print $1}')" == "$hash" ]] || die 'runtime snapshot validation failed'
      if ! ln -- "$temporary" "$target" 2>/dev/null; then
        file_metadata "$target" 600 'concurrently published runtime snapshot'
        [[ "$(sha256sum "$target" | awk '{print $1}')" == "$hash" ]] || die 'concurrently published runtime snapshot content drifted'
      fi
    )
    status=$?
    set -e
    rm -f -- "$temporary"
    runtime_release_signals
    (( status == 0 )) || exit "$status"
  fi
  APP_SNAPSHOT="$target"
}

validate_compose_model() {
  local temporary_dir status
  runtime_defer_signals
  temporary_dir="$(mktemp -d)" || { runtime_release_signals; die 'could not allocate temporary Compose validation directory'; }
  APP_BLUE_IMAGE="$APP_IMAGE"; APP_GREEN_IMAGE="$APP_IMAGE"
  # A subshell, because die exits past RETURN traps; the parent always
  # removes the secret-bearing temporary snapshot.
  set +e
  (
    set -e
    chmod 0700 "$temporary_dir" || die 'could not protect temporary Compose validation directory'
    APP_SNAPSHOT="$temporary_dir/app.snapshot.env"; ROUTES_DIR="$temporary_dir"
    snapshot_content > "$APP_SNAPSHOT"
    chmod 0600 "$APP_SNAPSHOT" || die 'could not protect temporary Compose validation snapshot'
    compose config --quiet >/dev/null || die 'the resolved Compose model is invalid'
  )
  status=$?
  set -e
  rm -rf -- "$temporary_dir"
  runtime_release_signals
  (( status == 0 )) || exit "$status"
  APP_SNAPSHOT=''; ROUTES_DIR=''
}

# preflight_runtime validates everything except the release manifest: the
# runtime file, the image lock, and the locked Caddy and PostgreSQL images.
# deploy/release.sh recover needs no manifest and uses only this part.
preflight_runtime() {
  [[ ${EUID:-999} -eq 0 ]] || die 'must run as root'
  require_command docker; require_command python3; require_command git; require_command stat; require_command sha256sum; require_command install; require_command ln
  require_command timeout; require_command mktemp; require_command mv; require_command sync
  docker compose version >/dev/null 2>&1 || die 'Docker Compose plugin is unavailable'
  safe_path "$runtime_file" MAWAREETH_RUNTIME_FILE
  safe_path "$lock_file" MAWAREETH_RUNTIME_IMAGE_LOCK
  safe_path "$state_dir" MAWAREETH_RUNTIME_DIR
  file_metadata "$runtime_file" 600 'runtime file'
  load_raw_env "$runtime_file"
  validate_values
  validate_origin_tls
  file_metadata "$lock_file" 644 'runtime image lock'
  load_lock
  validate_image "${locked[CADDY_IMAGE]}"
  validate_image "${locked[POSTGRES_IMAGE]}"
}

preflight() {
  [[ ${EUID:-999} -eq 0 ]] || die 'must run as root'
  safe_path "$manifest_file" MAWAREETH_RELEASE_MANIFEST
  preflight_runtime
  [[ -n "$manifest_file" ]] || die 'MAWAREETH_RELEASE_MANIFEST is required'
  validate_manifest
  validate_image "$APP_IMAGE"
}

compose() { compose_bounded '' "$@"; }

# compose_bounded SECONDS ARGS... runs Compose with a sanitized environment that
# carries both slot images, the persisted route directory and the edge settings
# and, unless SECONDS is empty, under a hard time limit. Docker never inherits
# the deploy lock descriptor.
compose_bounded() {
  local limit="$1"; shift
  local -a runner=()
  [[ -z "$limit" ]] || runner=(timeout --kill-after=5 "$limit")
  env -i PATH="$PATH" HOME="${HOME:-/root}" APP_BLUE_IMAGE="$APP_BLUE_IMAGE" APP_GREEN_IMAGE="$APP_GREEN_IMAGE" \
    APP_SNAPSHOT="$APP_SNAPSHOT" ROUTES_DIR="$ROUTES_DIR" DOMAIN="${runtime_values[DOMAIN]}" \
    EDGE_MODE="$(compose_edge_mode)" REDIRECT_DOMAIN="${runtime_values[REDIRECT_DOMAIN]:-}" EDGE_TLS_DIR="$(edge_tls_source)" \
    POSTGRES_DB="${runtime_values[POSTGRES_DB]}" POSTGRES_USER="${runtime_values[POSTGRES_USER]}" POSTGRES_PASSWORD="${runtime_values[POSTGRES_PASSWORD]}" \
    CADDY_IMAGE="${locked[CADDY_IMAGE]}" POSTGRES_IMAGE="${locked[POSTGRES_IMAGE]}" \
    "${runner[@]}" docker compose --project-name "$project" --project-directory "$deploy_dir" -f "$compose_file" "$@" 9>&-
}

other_slot() {
  case "$1" in blue) printf 'green\n' ;; green) printf 'blue\n' ;; *) return 1 ;; esac
}

# The canonical persisted route for a slot. Every proxied response is stamped
# with the serving slot so edge verification cannot pass against the wrong one.
route_content() {
  printf 'reverse_proxy app-%s:8000 {\n\thealth_uri /health/ready/\n\thealth_interval 10s\n\thealth_timeout 3s\n\thealth_status 200\n\theader_down X-Mawareeth-Slot %s\n}\n' "$1" "$1"
}

# atomic_write TARGET MODE CONTENT publishes CONTENT and a final newline through
# a same-directory temporary file that is fsynced before the rename; the
# directory is fsynced after it, so readers and crash recovery see either the
# old or the new file.
atomic_write() {
  local target="$1" mode="$2" content="$3" temporary
  temporary="$(mktemp "${target%/*}/.tmp.XXXXXX")" || return 1
  if printf '%s\n' "$content" > "$temporary" && chmod "$mode" "$temporary" && sync -- "$temporary" \
    && mv -f -- "$temporary" "$target" && sync -- "${target%/*}"; then
    return 0
  fi
  rm -f -- "$temporary"
  return 1
}

state_subdir() {
  local path="$1" mode="$2" create="$3"
  if [[ -e "$path" || -L "$path" ]]; then
    [[ -d "$path" && ! -L "$path" ]] || die "runtime state path ${path##*/} must be a directory"
    [[ "$(stat -c '%u:%g:%a' "$path")" == "0:0:$mode" ]] || die "runtime state directory ${path##*/} must be root:root mode $mode"
  elif [[ "$create" == create ]]; then
    install -d -o root -g root -m "$mode" "$path" || die "could not create runtime state directory ${path##*/}"
  else
    die "runtime state directory ${path##*/} is missing; run deploy/runtime.sh prepare first"
  fi
}

# ensure_state_subdirs create|existing
ensure_state_subdirs() {
  state_subdir "$slots_dir" 700 "$1"
  state_subdir "$routes_dir" 755 "$1"
  ensure_edge_placeholder "$1"
  ROUTES_DIR="$routes_dir"
}

any_slot_record() {
  local slot
  for slot in blue green; do
    [[ ! -e "$slots_dir/$slot.env" && ! -L "$slots_dir/$slot.env" ]] || return 0
  done
  return 1
}

route_seed_content() {
  [[ -f "$route_seed" && ! -L "$route_seed" ]] || die "tracked route seed $route_seed is missing; restore it from the deployment bundle"
  [[ "$(tr -d '\r' < "$route_seed")"$'\n' == "$(route_content blue)"$'\n' ]] || die 'tracked route seed must be the canonical blue route'
  route_content blue
}

# seed_route publishes the tracked blue seed as the persisted route only when no
# route exists and no release has ever been recorded.
seed_route() {
  local content
  if [[ -e "$route_file" || -L "$route_file" ]]; then return 0; fi
  ! any_slot_record || die "persisted route $route_file is missing but slot records exist; follow the manual recovery steps in deploy/README.md"
  content="$(route_seed_content)"
  atomic_write "$route_file" 0644 "$content" || die 'could not seed the persisted route'
  info 'seeded the persisted route to blue'
}

# read_active_slot sets ACTIVE_SLOT from the persisted route file, the
# active-slot authority; returns 1 when the route file is absent.
read_active_slot() {
  local content slot candidate
  # Caddy imports every routes/*.caddy, so any other file would be served too.
  for candidate in "$routes_dir"/*.caddy; do
    [[ ! -e "$candidate" && ! -L "$candidate" ]] || [[ "$candidate" == "$route_file" ]] \
      || die "unexpected route file ${candidate##*/} in $routes_dir; only active-slot.caddy may exist there"
  done
  [[ -e "$route_file" || -L "$route_file" ]] || return 1
  file_metadata "$route_file" 644 'persisted route file'
  content="$(< "$route_file")" || die 'cannot read the persisted route file'
  for slot in blue green; do
    if [[ "$content"$'\n' == "$(route_content "$slot")"$'\n' ]]; then ACTIVE_SLOT="$slot"; return 0; fi
  done
  die 'persisted route file is not a recognized blue/green route'
}

slot_record_content() { printf 'IMAGE=%s\nCOMMIT=%s\nSNAPSHOT=%s\n' "$1" "$2" "$3"; }

# read_slot_record SLOT [SUFFIX] sets SLOT_IMAGE, SLOT_COMMIT and SLOT_SNAPSHOT;
# returns 1 when the record is absent.
read_slot_record() {
  local file="$slots_dir/$1.env${2:-}" content pattern
  [[ -e "$file" || -L "$file" ]] || return 1
  file_metadata "$file" 600 "$1 slot record"
  content="$(< "$file")" || die "cannot read the $1 slot record"
  pattern='^IMAGE=(ghcr\.io/[a-z0-9._/-]+@sha256:[0-9a-f]{64})'$'\n''COMMIT=([0-9a-f]{40})'$'\n''SNAPSHOT=([0-9a-f]{64}\.snapshot\.env)$'
  [[ "$content" =~ $pattern ]] || die "the $1 slot record is malformed"
  SLOT_IMAGE="${BASH_REMATCH[1]}"
  SLOT_COMMIT="${BASH_REMATCH[2]}"
  SLOT_SNAPSHOT="${BASH_REMATCH[3]}"
}

# Compose interpolates both slot images. An unrecorded slot borrows FALLBACK;
# runtime commands never start the idle slot.
load_slot_images() {
  local fallback="$1" slot image
  for slot in blue green; do
    image="$fallback"
    if [[ -d "$slots_dir" ]] && read_slot_record "$slot"; then image="$SLOT_IMAGE"; fi
    if [[ "$slot" == blue ]]; then APP_BLUE_IMAGE="$image"; else APP_GREEN_IMAGE="$image"; fi
  done
  ROUTES_DIR="$routes_dir"
}

# journal_status returns 0 when the deploy journal is absent or idle, 1 when it
# records an unfinished deploy, and 2 when it is unsafe or malformed. Both the
# current eleven-line format and the legacy ten-line one (without the final
# records= line) are accepted. The parsed fields are left in journal_values;
# journal_values[records] is empty for a legacy journal.
declare -gA journal_values=()
journal_status() {
  local content pattern index name
  local -a names=(phase prior_slot candidate_slot manifest_commit prior_commit result started_at updated_at deploy_log migrate_log)
  journal_values=()
  [[ -e "$journal_file" || -L "$journal_file" ]] || return 0
  [[ -f "$journal_file" && ! -L "$journal_file" ]] || return 2
  [[ "$(stat -c '%u:%g:%a' "$journal_file" 2>/dev/null)" == '0:0:600' ]] || return 2
  content="$(< "$journal_file")" || return 2
  pattern='^phase=(idle|candidate-starting|migrating|candidate-ready|switching|verifying|draining|restore-failed)'$'\n'
  pattern+='prior_slot=(blue|green)?'$'\n''candidate_slot=(blue|green)'$'\n'
  pattern+='manifest_commit=([0-9a-f]{40})'$'\n''prior_commit=([0-9a-f]{40})?'$'\n'
  pattern+='result=(in-progress|verified|success|failed:[a-z-]+)'$'\n'
  pattern+='started_at=([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z)'$'\n'
  pattern+='updated_at=([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z)'$'\n'
  pattern+='deploy_log=(/[^[:cntrl:]]+)'$'\n''migrate_log=(/[^[:cntrl:]]+)('$'\n''records=(untouched|replaced))?$'
  [[ "$content" =~ $pattern ]] || return 2
  for index in "${!names[@]}"; do
    name="${names[$index]}"
    journal_values[$name]="${BASH_REMATCH[$((index + 1))]}"
  done
  journal_values[records]="${BASH_REMATCH[12]}"
  [[ "${journal_values[phase]}" == idle ]] || return 1
}

journal_refusal() {
  printf '%s\n' "deploy journal $journal_file $1: an earlier deploy did not finish cleanly.
Run deploy/release.sh recover as root (preview with deploy/release.sh recover --dry-run). If recover refuses,
for example for a legacy ten-line journal, follow the manual recovery steps in deploy/README.md."
}

# acquire_deploy_lock holds an exclusive non-blocking lock on descriptor 9 for
# the rest of the process; returns 1 when another operation holds it.
acquire_deploy_lock() {
  require_command flock
  exec 9>>"$deploy_lock_file" || die "cannot open $deploy_lock_file"
  flock -n 9
}

# Mutating runtime commands serialize with deploys and refuse to act while an
# unfinished deploy is journaled.
guard_mutation() {
  local status=0
  ensure_state_dir create
  acquire_deploy_lock || die "another deploy or runtime operation holds $deploy_lock_file"
  journal_status || status=$?
  case "$status" in
    0) ;;
    1) die "$(journal_refusal 'is not idle')" ;;
    *) die "$(journal_refusal 'is unsafe or malformed')" ;;
  esac
}

runtime_prepare() {
  preflight; validate_compose_model
  guard_mutation
  prepare_volumes; write_snapshot
  ensure_state_subdirs create; seed_route
  info "prepared immutable runtime snapshot ${APP_SNAPSHOT##*/}"
}

# up restarts the recorded active release only; releases change through
# deploy/release.sh deploy, which also bootstraps the first one.
# `up --no-edge` is for a restore: PostgreSQL and the active slot without Caddy, so
# that no traffic arrives before the restored data is checked, and without waiting
# for the slot's readiness, as a restored schema may need `migrate` first.
runtime_up() {
  local active hash edge=1
  case "$#:${1:-}" in
    0:) ;;
    1:--no-edge) edge=0 ;;
    *) die 'usage: runtime.sh up [--no-edge]' ;;
  esac
  [[ "$startup_timeout" =~ ^[1-9][0-9]{0,3}$ ]] || die 'MAWAREETH_RUNTIME_WAIT_TIMEOUT must be 1-9999 seconds'
  preflight; validate_compose_model
  guard_mutation
  ensure_state_subdirs existing
  read_active_slot || die 'no persisted route exists; run deploy/runtime.sh prepare, then bootstrap with deploy/release.sh deploy'
  active="$ACTIVE_SLOT"
  read_slot_record "$active" || die "app-$active has no release record; bootstrap the first release with deploy/release.sh deploy"
  [[ "$SLOT_IMAGE" == "$APP_IMAGE" ]] || die "app-$active records a different image than the manifest; use deploy/release.sh deploy to change releases"
  [[ "$SLOT_COMMIT" == "$APP_COMMIT" ]] || die "app-$active records a different commit than the manifest; use deploy/release.sh deploy to change releases"
  hash="$(snapshot_hash)" || die 'cannot hash the runtime configuration'
  [[ "$SLOT_SNAPSHOT" == "$hash.snapshot.env" ]] || die 'runtime configuration differs from the active slot snapshot; rotate configuration separately'
  prepare_volumes; use_existing_snapshot
  load_slot_images "$APP_IMAGE"
  compose up -d --no-build --pull never --wait --wait-timeout "$startup_timeout" postgres || die 'PostgreSQL did not become healthy'
  if ((edge == 0)); then
    compose up -d --no-build --pull never --no-deps "app-$active" || die "app-$active did not start"
    info "app-$active started without Caddy; runtime.sh up starts the edge"
    return 0
  fi
  compose up -d --no-build --pull never --no-deps --wait --wait-timeout "$startup_timeout" "app-$active" || die "app-$active did not become healthy"
  compose up -d --no-build --pull never --no-deps caddy || die 'Caddy did not start'
}

# status and logs are read-only: they never create state or snapshots and
# tolerate configuration drift. Compose only needs some readable env file, so
# use the current snapshot, else the active slot's recorded one, else a
# protected temporary rendering removed on exit.
inspect_tmp=''
runtime_inspect() {
  local hash candidate
  preflight
  APP_SNAPSHOT=''
  if hash="$(snapshot_hash)" && [[ -f "$state_dir/$hash.snapshot.env" ]]; then
    APP_SNAPSHOT="$state_dir/$hash.snapshot.env"
  elif [[ -d "$slots_dir" ]]; then
    for candidate in blue green; do
      if read_slot_record "$candidate" && [[ -f "$state_dir/$SLOT_SNAPSHOT" ]]; then APP_SNAPSHOT="$state_dir/$SLOT_SNAPSHOT"; break; fi
    done
  fi
  if [[ -z "$APP_SNAPSHOT" ]]; then
    inspect_tmp="$(mktemp -d)" || die 'could not allocate a temporary inspection directory'
    trap 'rm -rf -- "${inspect_tmp:-}"' EXIT
    snapshot_content > "$inspect_tmp/app.snapshot.env" || die 'could not render a temporary inspection snapshot'
    APP_SNAPSHOT="$inspect_tmp/app.snapshot.env"
  fi
  load_slot_images "$APP_IMAGE"
}

# Sourced by deploy/release.sh; dispatch only when executed directly.
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  case "${1:-}" in
    prepare) runtime_prepare ;;
    up) shift; runtime_up "$@" ;;
    config) preflight; validate_compose_model ;;
    status) runtime_inspect; compose ps ;;
    logs) shift; runtime_inspect; compose logs "$@" ;;
    down) preflight; validate_compose_model; guard_mutation; write_snapshot; load_slot_images "$APP_IMAGE"; compose down ;;
    *) die 'usage: runtime.sh {prepare|up [--no-edge]|config|status|logs|down}' ;;
  esac
fi
