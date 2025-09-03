# Prescription Verifier Full Deployment

## Setup
1. Edit `.env` and set your backend image, domain, and email.
2. Run:
   ```bash
   chmod +x init-letsencrypt.sh
   ./init-letsencrypt.sh
   docker-compose up -d
   ```

## Features
- React + Tailwind frontend
- Nginx reverse proxy
- Let's Encrypt SSL (auto-renew)
- Docker Compose full-stack deployment

## Environment Variables
- `VITE_API_BASE=https://yourdomain.com/api`
- `BACKEND_IMAGE=your-backend-image:latest`
- `DOMAIN=yourdomain.com`
- `EMAIL=admin@yourdomain.com`

## License
MIT
