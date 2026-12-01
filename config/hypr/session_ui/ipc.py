"""Deliver a launcher request while a resident window may be retiring."""
import socket


def send(path, payload=b'', *, confirm=False):
    try:
        with socket.socket(socket.AF_UNIX) as peer:
            peer.settimeout(.15)
            peer.connect(str(path))
            if payload:
                peer.sendall(payload)
            if not confirm:
                return True
            # The endpoint can start listening before Qt finishes constructing
            # the editor. Give it time to accept this click or close its socket.
            peer.settimeout(5)
            try:
                if peer.recv(16):
                    return True
            except TimeoutError:
                # A busy or still-initializing UI owns the queued request.
                return True
            # Older UIs close a handled request without replying. If the
            # listener went away instead, let the launcher start a fresh UI.
            with socket.socket(socket.AF_UNIX) as current:
                current.settimeout(.15)
                current.connect(str(path))
                return (current.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
                        == peer.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
    except OSError:
        return False
