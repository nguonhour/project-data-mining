FROM nginx:1.30.9-alpine
COPY infra/backend/nginx.conf /etc/nginx/conf.d/default.conf
COPY web/frontend/dist/ /usr/share/nginx/html/
