FROM quay.io/frrouting/frr:10.0.1

RUN apk add --no-cache bash openssh iproute2 iputils sudo tcpdump \
    && ssh-keygen -A \
    && adduser -D -s /bin/bash admin \
    && echo "admin:admin123" | chpasswd \
    && (addgroup admin frrvty || true) \
    && echo "admin ALL=(ALL) NOPASSWD: ALL" >> /etc/sudoers \
    && sed -i 's/#PasswordAuthentication.*/PasswordAuthentication yes/' /etc/ssh/sshd_config

COPY start.sh /usr/local/bin/start.sh
RUN sed -i 's/\r$//' /usr/local/bin/start.sh && chmod +x /usr/local/bin/start.sh

ENTRYPOINT ["/sbin/tini", "--", "/usr/local/bin/start.sh"]