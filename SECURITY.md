# Security notes

## Current authentication status

P.A.B.L.O currently runs as a LiveKit Agents worker. The repository does not contain an application login screen, password store, user database, OAuth callback, or application-issued user session. The desktop-control switches below are local safety gates; they are **not** a substitute for user authentication or per-user authorization.

Before exposing P.A.B.L.O to multiple users or remote clients, implement a trusted identity flow that:
1. Authenticates users in a backend you control.
2. Issues short-lived LiveKit access tokens from that backend only.
3. Restricts each token to the intended room and participant identity.
4. Checks the connected participant identity against an authorization policy before enabling privileged tools.
5. Separates normal assistant permissions from desktop-control and destructive file-operation permissions.
6. Revokes sessions on logout and applies short token/session lifetimes.

Never put the LiveKit API secret or third-party API keys in browser/client code. Do not accept a participant identity supplied by an untrusted client as proof of identity; the LiveKit server must validate its signed access token.

## Local environment setup

1. Copy .env.example to .env.
2. Fill in credentials locally.
3. Keep .env out of version control. .gitignore excludes .env and other .env.* files while allowing .env.example.
4. Rotate any credential immediately if it was ever committed or shared.

## Desktop automation controls

Desktop automation is disabled by default:

- PABLO_ENABLE_DESKTOP_CONTROL=false
- PABLO_CONTROL_TIMEOUT_SECONDS=15
- PABLO_ALLOW_DESTRUCTIVE_FILE_ACTIONS=false

Set PABLO_ENABLE_DESKTOP_CONTROL=true only on a trusted local machine where you intend to allow the assistant to control the desktop. The keyboard/mouse controller serializes tool actions, closes its temporary activation window in a finally block, and limits the activation window to at most 60 seconds.

Rename and delete operations require the separate PABLO_ALLOW_DESTRUCTIVE_FILE_ACTIONS=true setting.

These environment switches do not establish who is speaking to the agent. Do not deploy the current worker as a multi-user remote desktop-control service until participant authentication and authorization are implemented.
