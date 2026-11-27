#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

root=/home/ubuntu/vitaly/backend
state="$root/.deploy"
mkdir -p "$state/releases" "$state/backups"
exec 9>"$state/lock"
flock -w 300 9

source_dir=${1:?release directory required}
test -s "$source_dir/dist/index.html"
test -s "$source_dir/backend/manage.py"
test -s "$source_dir/ia/Dockerfile"
readarray -t versions < "$source_dir/versions"
[[ ${#versions[@]} == 2 && ${versions[0]} =~ ^backend=[a-f0-9]{40}$ && ${versions[1]} =~ ^frontend=[a-f0-9]{40}$ ]]
backend_sha=${versions[0]#backend=}
frontend_sha=${versions[1]#frontend=}

cd "$root"
app=(backend ia celery_worker celery_beat proxy)
base=(sudo -n docker compose --project-name backend -f docker-compose.yml -f compose.release.yml)
active="$state/active.yml"
previous=("${base[@]}")
if [[ -s "$active" ]]; then
    previous+=(-f "$active")
    if cmp -s "$source_dir/versions" "$state/versions"; then
        echo "Release already applied"
        exit 0
    fi
fi

# Keep existing data services and their volumes on the original Compose project.
"${base[@]}" exec -T db sh -ec 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
incoming=$(mktemp -d "$state/releases/${backend_sha:0:12}-${frontend_sha:0:12}.XXXXXX")
cp -a "$source_dir/backend" "$source_dir/ia" "$source_dir/dist" "$incoming/"
overlay="$incoming/compose.yml"
backend_image="vitaly-release-backend:$backend_sha"
ia_image="vitaly-release-ia:$backend_sha"
cat > "$overlay" <<EOF
services:
  backend:
    image: $backend_image
    build:
      context: $incoming/backend
    volumes:
      - $incoming/backend:/app
    restart: unless-stopped
  ia:
    image: $ia_image
    build:
      context: $incoming/ia
    volumes:
      - $incoming/ia:/app
    restart: unless-stopped
  celery_worker:
    image: $backend_image
    build:
      context: $incoming/backend
    volumes:
      - $incoming/backend:/app
    restart: unless-stopped
  celery_beat:
    image: $backend_image
    build:
      context: $incoming/backend
    volumes:
      - $incoming/backend:/app
    restart: unless-stopped
  proxy:
    volumes:
      - $incoming/dist:/usr/share/nginx/html:ro
    restart: unless-stopped
  db:
    restart: unless-stopped
  redis:
    restart: unless-stopped
  minio:
    restart: unless-stopped
EOF

candidate=("${base[@]}" -f "$overlay")
"${candidate[@]}" config --quiet
sudo -n docker image inspect "$backend_image" >/dev/null 2>&1 || "${candidate[@]}" build backend
sudo -n docker image inspect "$ia_image" >/dev/null 2>&1 || "${candidate[@]}" build ia
# Fail before migrating if the candidate drops required production settings.
"${candidate[@]}" run --rm --no-deps -T backend python manage.py shell -c     'import django, gunicorn; from django.conf import settings as s; assert django.VERSION[:2] >= (5, 2) and not s.DEBUG and s.SESSION_COOKIE_SECURE and s.CSRF_COOKIE_SECURE'
backup="$state/backups/$(date -u +%Y%m%dT%H%M%S)-${backend_sha:0:12}.dump"
"${base[@]}" exec -T db sh -ec 'pg_dump -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB"' > "$backup"
test -s "$backup"
"${base[@]}" exec -T db pg_restore --list < "$backup" >/dev/null
"${candidate[@]}" run --rm --no-deps -T backend python manage.py migrate --noinput

verify() {
    local app_code api_code
    for _ in {1..15}; do
        app_code=$(curl -sS --max-time 5 -o /dev/null -w '%{http_code}' https://vitaly-saude.duckdns.org/login) || app_code=000
        api_code=$(curl -sS --max-time 5 -o /dev/null -w '%{http_code}' https://vitaly-saude.duckdns.org/api/auth/user/) || api_code=000
        [[ $app_code == 200 && $api_code == 401 ]] && return 0
        sleep 2
    done
    return 1
}

if ! "${candidate[@]}" up -d --wait --wait-timeout 90 --no-build --no-deps "${app[@]}" || ! verify; then
    echo "App verification failed. Restoring previous containers. Database migrations need separate review."
    "${previous[@]}" up -d --wait --wait-timeout 90 --no-build --no-deps "${app[@]}"
    exit 1
fi
cp "$overlay" "$state/active.next"
mv "$state/active.next" "$active"
cp "$source_dir/versions" "$state/versions.next"
mv "$state/versions.next" "$state/versions"
for service in db redis minio; do
    container=$("${base[@]}" ps -q "$service")
    test -n "$container"
    sudo -n docker update --restart unless-stopped "$container" >/dev/null
done
cat "$state/versions"
