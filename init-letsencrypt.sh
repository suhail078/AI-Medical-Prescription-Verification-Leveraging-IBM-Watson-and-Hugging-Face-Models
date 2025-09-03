#!/bin/bash

domains=(yourdomain.com)
email="admin@yourdomain.com"
staging=0

if ! [ -x "$(command -v docker-compose)" ]; then
  echo "Error: docker-compose is not installed." >&2
  exit 1
fi

rsa_key_size=4096
data_path="./certbot"
mkdir -p "$data_path/www" "$data_path/conf"

echo "### Creating dummy certificate for $domains ..."
path="/etc/letsencrypt/live/${domains[0]}"
mkdir -p "$data_path/conf/live/${domains[0]}"
docker-compose run --rm --entrypoint "  sh -c 'mkdir -p $path && openssl req -x509 -nodes -newkey rsa:$rsa_key_size -days 1   -keyout "$path/privkey.pem" -out "$path/fullchain.pem" -subj "/CN=localhost"'"  certbot

echo "### Starting nginx ..."
docker-compose up -d nginx

echo "### Requesting Let's Encrypt certificate for $domains ..."
email_arg="--register-unsafely-without-email"
if [ -n "$email" ]; then
  email_arg="--email $email"
fi

staging_arg=""
if [ $staging != "0" ]; then
  staging_arg="--staging"
fi

docker-compose run --rm --entrypoint "  certbot certonly --webroot -w /var/www/certbot   $staging_arg $email_arg -d ${domains[*]} --rsa-key-size $rsa_key_size   --agree-tos --force-renewal" certbot

echo "### Reloading nginx ..."
docker-compose exec nginx nginx -s reload
