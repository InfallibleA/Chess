FROM nginx:1.27-alpine

COPY nginx.conf /etc/nginx/nginx.conf
COPY snippets/proxy_headers.conf /etc/nginx/snippets/proxy_headers.conf
COPY conf.d/default.conf /etc/nginx/conf.d/default.conf
COPY html/index.html /usr/share/nginx/html/index.html

EXPOSE 80
