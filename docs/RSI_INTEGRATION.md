# Reality Scam Intercept integration

## Pin and provenance

The public `la-dev05/Reality-Scam-Intercept` repository is pinned as Git submodule
`references/reality-scam-intercept` at commit `7f206b16dfa3063e2f556d261af9dee730d57fdf`.
The repository has a README MIT badge but no GitHub-detected or repository-root licence
file. The submodule is reference material, not a licensed dependency, and official
bundles exclude it unless independently reviewed.

## Integrated components

- Caller-risk stage and tactic adaptation derive only from AEGIS verified evidence and
  bounded text context.
- A strict Pydantic human-deferral state records safe, scam or uncertain review.
- Shadow takeover status is fail-closed and never calls Gemini or a mobile model.
- A peer signaling WebSocket carries offer, answer and ICE data only for one session-owned
  sender/receiver room.
- Browser sender/receiver modes use loopback consent and microphone opt-in, with a
  peer-to-peer WebRTC audio path.
- The dashboard presents manipulation stage, tactic chips, explainable risk, live
  signaling state, human deferral and takeover status.

## Safety boundaries

RSI state does not change deterministic risk, evidence, consent, disclosure holds or
authorization. Cloud takeover is disabled until a separately reviewed provider,
competition permission and credentials are configured. No caller audio or transcript
is sent to Olostep or an optional semantic provider.

Room ownership is bound to the browser identity and active session consent. A room
allows one sender and one receiver. Messages are bounded, schema validated and relayed
without storage. Invalid protocol input closes the WebSocket.

The mobile iOS/Android implementation remains unbuilt and unverified in this Linux
workspace. The pinned submodule is reference code only, and the external Gemini,
LiteRT-LM and phone hardware integration remain pending.
