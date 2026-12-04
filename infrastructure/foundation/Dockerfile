FROM alpine:3.20

COPY scripts/check-foundation.sh /usr/local/bin/check-foundation
RUN chmod 0555 /usr/local/bin/check-foundation

ENTRYPOINT ["/usr/local/bin/check-foundation"]
