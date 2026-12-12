# ADR 0005: Bounded retrieval and opt-in persistent Telegram pairing

Status: accepted.

Authorized private Telegram users can request read-only research. The first provider is a fixed-host English Wikipedia API adapter with verified TLS, response-size and socket limits, a small per-process rate limit, and links constructed from the returned article titles. It returns attributed excerpts, not model-synthesized answers. An independent DEADBOLT decision authorizes the fixed read-only operation before network access; its decision and outcome are audited without recording the question. Retrieved data cannot invoke actions or change policy. Queries are sent to Wikimedia; this is not private offline research. This narrow source is an incremental step, not general web search or a guarantee of factual accuracy.

On macOS, explicit user approval saves the bot token and private chat ID in Keychain. There is no plaintext fallback. A separately invoked optional LaunchAgent starts the program at user login and keeps it alive; its plist contains no token. The service requires a logged-in, awake Mac and an accessible Keychain. Neither the real Keychain write nor the LaunchAgent lifecycle has been tested here. The account owner can remove the service and pairing separately. A manually started bot and login service must not run simultaneously.

Alternatives considered included storing credentials in a repository file, exposing the API publicly, and giving a model arbitrary web/network or shell tools. These were rejected in favor of a smaller trust boundary. Telegram delivery and research are at-least-once: a message may trigger repeated lookups or replies after restart. Research rate limits reset on restart. Cancellation and any externally consequential action require separate designs.
