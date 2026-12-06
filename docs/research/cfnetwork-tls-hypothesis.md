# Research note: CFNetwork and TLS 1.3 session tickets (unconfirmed hypothesis)

**Status: unconfirmed.** Nothing in this project depends on this hypothesis.

## Hypothesis

A public workaround suggests that Apple Devices' HTTPS stack (`CFNetwork.dll`, seen at file version
`520.59.0.1`) stalls when the CDN host `fcs-keys-pub-prod.cdn-apple.com` sends TLS 1.3
NewSessionTicket messages in the same TCP segment as the HTTP response. The request then times out
(`-1001`) and the restore fails with 1109.

## What supports it

- The 1109 failures show HTTP timeouts with no response headers right before the WKMS key error.
- `wkms-public.apple.com` redirects to the CDN host, which answers quickly to other clients.
- OpenSSL-based clients (Python `requests`, curl) fetch the same resource without problems.

## What is missing

- No packet capture of a failing Apple Devices request exists.
- The Apple Devices log does not print the URL it requested.
- The public workaround reports "worked for me" without captures or logs.

## Proposed experiment (no device needed)

1. Start a Wireshark capture filtered on the CDN host.
2. Make a request to the key URL pattern with a CFNetwork-based client on Windows and, separately, with
   OpenSSL. Use a URL that does not consume a real key, or ask Apple-independent maintainers for a
   suitable test endpoint.
3. Compare: does the server send NewSessionTicket together with application data? Does the CFNetwork
   client stop reading afterwards?
4. Repeat with TLS 1.2 forced on the client side, if possible, to see whether the stall disappears.

Rules for the experiment: do not modify the hosts file, DNS or firewall of a production machine, do not
disable certificate validation, and do not publish captures that contain tokens or key identifiers.

## Why the tool does not use the hosts/relay workaround

It changes system networking, needs administrator rights, intercepts Apple traffic and is unnecessary when
pymobiledevice3 downloads the key itself.
