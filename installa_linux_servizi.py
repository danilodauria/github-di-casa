# Modelli di configurazione per Linux (nginx e servizio systemd di Forgejo).
# Autore: Danilo D'Auria · licenza MIT.

NGINX_PAGINE = """server {
    # Raggiungibile da questo PC e dagli altri dispositivi di casa
    listen 8080;
    server_name _;
    root __PAGINE__;
    index index.html;
    charset utf-8;

    # I collegamenti scritti per esteso verso danilodauria.github.io
    # vengono riportati qui, cosi' le pagine restano navigabili offline.
    sub_filter_types text/css application/javascript application/json application/xml application/manifest+json;
    sub_filter 'https://danilodauria.github.io/' '/';
    sub_filter_once off;

    location / {
        try_files $uri $uri/ $uri.html =404;
    }
    error_page 404 /404.html;
    location ~ /\\.(?!well-known) { deny all; }
}
"""

SERVIZIO_FORGEJO = """[Unit]
Description=Forgejo (GitHub di casa)
After=network.target

[Service]
Type=simple
User=git
Group=git
WorkingDirectory=__LAVORO__
ExecStart=/usr/local/bin/forgejo web --config __CONFIG__ --work-path __LAVORO__
Restart=always
Environment=USER=git HOME=/home/git FORGEJO_WORK_DIR=__LAVORO__

[Install]
WantedBy=multi-user.target
"""
