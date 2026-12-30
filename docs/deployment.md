# Deployment
Free for development: local Docker Compose, Google/Firebase free tiers. Production needs a VPS with a public IP and domain (for backend and coturn), TLS certificates (Let's Encrypt is free), and TURN bandwidth, which is the main recurring cost. Put certs in `infrastructure/nginx/certs`.
