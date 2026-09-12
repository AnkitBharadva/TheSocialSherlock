FROM alpine:latest

RUN apk add --no-cache tor lyrebird

COPY torrc /etc/tor/torrc

RUN mkdir -p /var/lib/tor/pt_state && chown -R tor:tor /etc/tor /var/lib/tor && chmod 700 /var/lib/tor

ENV TOR_PT_STATE_LOCATION=/var/lib/tor/pt_state

USER root

CMD ["tor", "-f", "/etc/tor/torrc"]
