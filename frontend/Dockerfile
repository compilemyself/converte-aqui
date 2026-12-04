FROM php:8.3-apache

RUN apt-get update \
    && apt-get install -y --no-install-recommends libcurl4-openssl-dev \
    && docker-php-ext-install curl \
    && rm -rf /var/lib/apt/lists/*

COPY frontend/public/ /var/www/html/

RUN printf "upload_max_filesize=11M\npost_max_size=12M\nmax_execution_time=130\nmax_input_time=120\ndisplay_errors=Off\nlog_errors=On\nexpose_php=Off\n" \
    > /usr/local/etc/php/conf.d/converteaqui.ini

ENV PORT=10000

EXPOSE 10000

CMD ["sh", "-c", "sed -ri \"s/Listen 80/Listen ${PORT:-10000}/\" /etc/apache2/ports.conf && sed -ri \"s/<VirtualHost \\*:80>/<VirtualHost *:${PORT:-10000}>/\" /etc/apache2/sites-available/000-default.conf && exec apache2-foreground"]
