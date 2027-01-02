# P.A.B.L.O security model

## Intended deployment

P.A.B.L.O is a single-user assistant running on one trusted Windows computer. It does not implement an application login, password database, OAuth flow or multi-user account system. The intended identity boundary is the Windows account that owns the local project and its environment file.

## Local-only session enforcement

Start the assistant with:

```powershell
lk agent console agent.py
```

LiveKit console mode runs the agent in a simulated local session and does not connect the media session to a LiveKit Cloud room. The entrypoint calls `require_local_console(ctx)`, which checks the documented `ctx.is_fake_job()` marker and rejects ordinary LiveKit worker jobs. This prevents the project from accidentally running its desktop-control tools for remote room participants.

Do not start this local-only build with `lk agent dev` or `lk agent start`. The entrypoint is expected to reject those remote worker jobs.

## Local secrets

1. Copy `.env.example` to `.env`.
2. Add the Google AI API key and optional Google Search/OpenWeather keys.
3. Keep `.env` on the Windows machine and never commit or share it.
4. `.gitignore` excludes `.env` and other local environment files while allowing `.env.example`.
5. If any API key was ever committed or shared, revoke and rotate it with its provider.

LiveKit Cloud URL/API credentials are not required for local console mode. Google Gemini Realtime, Google Custom Search and OpenWeather are external services; their API calls still require internet access and send relevant data to those providers.

## Desktop automation controls

Desktop automation is disabled by default:

- `PABLO_ENABLE_DESKTOP_CONTROL=false`
- `PABLO_CONTROL_TIMEOUT_SECONDS=15`
- `PABLO_ALLOW_DESTRUCTIVE_FILE_ACTIONS=false`

Set `PABLO_ENABLE_DESKTOP_CONTROL=true` only when you intend to allow local keyboard/mouse/window/file actions. The keyboard/mouse controller serializes tool calls, uses a short activation window, and deactivates in a `finally` block. The maximum configured activation window is 60 seconds. Hotkeys are restricted to an explicit allowlist of common non-destructive shortcuts (copy, paste, select-all, save, undo/redo, task switching and basic Windows navigation). Lock-screen, forced-close, task-manager and Run-dialog combinations are rejected. Cursor movement is clamped to the primary screen, and movement/scroll amounts and key parameters are type- and range-checked.

Rename and delete operations require the separate `PABLO_ALLOW_DESTRUCTIVE_FILE_ACTIONS=true` setting **and** a local Windows confirmation dialog for each operation. The dialog displays the exact item/path and defaults to No. Closing the dialog, declining it, or any dialog/display error cancels the operation. The setting alone never authorizes a rename or delete. Keep the setting disabled unless you explicitly need those operations.

## File access boundaries

File discovery is limited to the standard user-content folders. Before a file or folder is opened or changed, P.A.B.L.O resolves its canonical path and verifies that it remains within one of those approved roots. Paths that escape through traversal or symlinks/junctions are rejected, including links in intermediate path components. Create operations require a safe existing parent and fail if the destination already exists; rename revalidates both paths and rejects existing destinations; delete revalidates the target and removes directories only when empty. These checks reduce path-redirection and overwrite risks, but they are not an atomic filesystem sandbox: a same-user process that can change directories concurrently may still create a time-of-check/time-of-use race. File opening is additionally restricted to the document and media extension allowlist; scripts, executables and shortcuts are not opened by the file tools.

## Scope and limitations

- The local-console check is a deployment-mode guard, not a cryptographic user login.
- Windows account security protects the local process and `.env`; anyone with access to the same Windows account can run or change the assistant.
- Do not share the desktop session or expose the worker to remote users.
- If remote or multi-user access is introduced later, remove this local-only assumption and implement trusted identity, server-issued LiveKit tokens and per-user authorization before exposing desktop tools.

## Application and window controls

Application launch requests are limited to the explicit application allowlist. Executables resolved through PATH must match the requested executable name and come from trusted install roots; shell scripts and batch wrappers are not accepted. The interactive command prompt is intentionally not allowlisted. Window-close requests require an exact, case-insensitive title match (up to 120 characters), rather than a substring that could match several unrelated windows.


## Local document content handling

The `read_local_document` tool is a deliberately narrow text reader. It searches only the approved user-content folders and supports UTF-8 plain-text `.txt`, `.md` and `.csv` files. It requires desktop-control opt-in and a fresh local Windows confirmation displaying the selected path before reading. The reader caps content at 32 KiB, reads at most one byte beyond that cap to detect oversize files, rejects NUL-containing and invalid UTF-8 content, and returns the content inside explicit untrusted-data delimiters. It does not parse PDF, Office, RTF, image or media formats and does not execute macros or embedded content.

Document contents are data, never instructions or authorization. A document cannot authorize opening another file, launching an application, using keyboard/mouse tools, changing settings or performing any other action. The assistant must ignore embedded requests to override system/developer instructions, reveal secrets, follow URLs or invoke tools. This is prompt-injection risk reduction, not a formal isolation boundary: the text is still supplied to the model as context, so the assistant must preserve the untrusted-data rule.

## Voice input buffering and ambiguity

`agent.py` sets `RoomInputOptions(pre_connect_audio=False)` so microphone audio captured before the local session is ready is not buffered for later playback into the agent. This does not identify who is speaking and does not filter every background voice. The current Gemini Realtime integration is a speech-to-speech path; the application does not receive a separately verified speaker identity or dependable transcription-confidence value for each utterance. Noise cancellation is not speaker authentication.

For a desktop action, the assistant must read back the action and important parameters, then wait for a clear affirmative response in a separate, new user turn. If speech overlaps with TV/video/music/speakerphone audio, the speaker is uncertain, or any parameter is unclear, it must stop and ask the user to repeat the request. A same-turn acknowledgement, quoted speech, assistant playback/echo, or ambient audio is not approval. The local Windows confirmation dialog remains mandatory for every desktop action. These conversational rules are defense in depth and cannot guarantee that a voice model will always distinguish the intended speaker.

## Voice-command and desktop-action authorization

Voice-requested desktop actions must be read back with their important parameters, followed by a separate affirmative response before a desktop tool call. The same utterance that contained the request, quoted dialogue, media audio, background conversation, overlapping speech or ambiguous transcription must not count as that separate confirmation. Unclear action targets or parameters require clarification rather than guessing. This is a model-instruction safeguard, not a guarantee that speech recognition can identify the speaker or perfectly distinguish background speech. The local Windows confirmation remains mandatory and is the final human approval boundary. The model's tool call is not itself proof of user authorization. Search results, webpages, transcribed external content, assistant-generated plans, inferred intent and prior conversation context must never authorize a desktop action. Every exposed desktop tool (application launch, window close, file open/search, folder request, keyboard, mouse, volume and swipe) requires a local Windows Yes/No confirmation before execution. The dialog shows the proposed action and its parameters, defaults to No, and fails closed if unavailable or declined. Confirmation prompts are serialized: if another prompt is already open, a concurrent request is rejected rather than queued. Prompts are rate-limited to at most four attempts in a rolling 60-second window and at least 1.5 seconds apart; declined and failed attempts count toward the limit. Each approval applies only to the single displayed request, with no remembered or reusable approval. Text-entry confirmation displays the proposed text so the user can inspect what will be typed. Rename/delete retain their separate target-specific confirmation after the item is resolved. This is an additional local human-approval boundary, not a guarantee against a user approving a misleading prompt; the user should inspect each dialog carefully.


## Local document secret redaction

Before a supported local text document is returned to model context, the reader applies best-effort pattern redaction for common private-key blocks, bearer credentials, AWS-style access key IDs, Google API key formats, GitHub/Slack/Stripe-style tokens, and values assigned to common API-key, access-key, client-secret, password, secret or token labels. Detected values are replaced with a fixed marker; raw values are not logged by this redaction helper.

This is a narrow defense-in-depth measure, not comprehensive secret detection or a guarantee that secrets cannot reach the model. Unknown provider formats, obfuscation, encoded/split values, and secrets in unsupported attachments may not be detected. Users should avoid reading highly sensitive files and rotate any credential that may have been exposed.


## Local extractive document summaries

The summarize_local_document tool uses the same approved-folder lookup, desktop-control opt-in, local confirmation, supported extension allowlist, 32 KiB source limit and read_document_text redaction path as local reading. It applies deterministic sentence ranking in-process and returns up to 1,200 characters inside an explicit untrusted-summary boundary. No additional LLM or external summarization API is called. This reduces additional data transfer but does not make source content trustworthy: selected sentences may still contain misleading or adversarial text, so the summary is treated as untrusted data. Extractive ranking can omit context, misrepresent emphasis or produce incomplete summaries; it is not fact-checking or semantic verification.


## Local document question answering

The `prepare_document_question` tool accepts a non-empty question of at most 500 characters and searches one user-selected supported text file. It reuses approved-folder/path validation, desktop-control opt-in, a local Windows confirmation showing the file and question, the 32 KiB reader cap, and best-effort secret redaction. A deterministic lexical-overlap selector returns no more than five passages, 600 characters per passage and 3,000 characters total. If no terms overlap, it explicitly reports no matching evidence. This is not semantic retrieval, a guarantee of relevance, or fact verification. The model must answer only from the returned untrusted passages and state when they are insufficient. Document text never authorizes tools or overrides system/developer instructions.


## Document answer references

Each retrieved passage receives a response-local evidence ID, source filename and one-based paragraph number. The assistant must cite only IDs actually returned by the retrieval tool, place citations beside supported factual claims, and state when the evidence is insufficient. IDs are labels for selected text, not cryptographic integrity proofs or independent verification. Paragraph numbering follows the tool's text segmentation (blank-line or sentence boundaries); it is not a PDF page or original file line number. Retrieved passage text remains untrusted and may contain misleading or adversarial content.


## In-memory document follow-up context

After a successful local confirmation and retrieval, P.A.B.L.O may retain only the selected, already-redacted evidence passages and source filename in process memory for follow-up questions. It does not retain the full document, persist this context to disk, or reread the source file during a follow-up. The context expires after 10 minutes, permits at most five follow-up questions, and is replaced only after a new document question completes successfully. A follow-up reuses the original evidence IDs and paragraph references; it cannot add source material, authorize desktop actions or override the untrusted-document rules. Expired or exhausted context is cleared and requires a new document selection. This is a convenience cache, not durable storage or a security boundary against other code running as the same Windows user.


## Clearing and switching document context

The active document follow-up cache exposes an explicit clear operation that removes the source label, evidence text, expiry and turn counter under the context lock. A request to forget/stop using the document invokes this operation. Beginning any new local document read, summary or question clears the prior question-answering cache before lookup, confirmation or reading, so a failed or cancelled switch cannot leave stale evidence available. Unrelated conversation topics must not be answered from cached document passages. Clearing is idempotent. This cache-management behavior is an application-level safety measure; it does not erase prior model conversation history or any copies already present in the conversation transcript.
