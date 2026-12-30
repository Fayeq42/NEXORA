# Architecture
Flutter app <-HTTPS/WSS-> Nginx -> FastAPI (REST + /ws signaling) -> PostgreSQL. Media flows peer-to-peer via WebRTC (DTLS-SRTP); when direct paths fail it relays through coturn. Signaling carries SDP offer/answer and ICE candidates. If the callee has no WebSocket, the server sends a high-priority FCM data message.
Note: DTLS-SRTP encrypts media hop-to-hop/peer-to-peer; this is NOT application-level end-to-end encryption, and the signaling server can see call metadata. A TURN relay forwards encrypted packets but cannot decrypt them.
