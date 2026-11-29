/* Optional AI step, bring-your-own-key: the visitor's Anthropic API key goes straight from their browser to
   api.anthropic.com through the official SDK. This site never sees the key, the CV or the result. */
const SDK_URL = "https://cdn.jsdelivr.net/npm/@anthropic-ai/sdk@1.8.0/+esm";

export const MODELS = [
  { id: "claude-opus-5-5", label: "Claude Opus 5.5 (best writing)", fallbacks: true },
  { id: "claude-sonnet-5-5", label: "Claude Sonnet 5.5 (cheaper)", fallbacks: true },
  { id: "claude-haiku-5-5", label: "Claude Haiku 5.5 (cheapest)", fallbacks: false }
];

/** An error whose message is already safe and clear to show to the visitor. */
class UserFacingError extends Error {}

let sdkPromise = null;
function loadSdk() {
  if (!sdkPromise) {
    sdkPromise = import(SDK_URL).catch((err) => {
      sdkPromise = null;
      throw new UserFacingError("Could not load the Anthropic SDK from the CDN. Check your connection or ad blocker. (" + err.message + ")");
    });
  }
  return sdkPromise;
}

function friendly(Anthropic, err) {
  if (err instanceof Anthropic.AuthenticationError) return "Anthropic rejected that API key. Check it in the AI settings.";
  if (err instanceof Anthropic.PermissionDeniedError) return "This key is not allowed to use that model.";
  if (err instanceof Anthropic.RateLimitError) return "Rate limited by Anthropic. Wait a minute and try again.";
  if (err instanceof Anthropic.BadRequestError) return "Anthropic refused the request: " + err.message;
  if (err instanceof Anthropic.APIConnectionError) return "Could not reach api.anthropic.com. Check your connection.";
  if (err instanceof Anthropic.APIError) return "Anthropic API error " + (err.status || "") + ": " + err.message;
  return err && err.message ? err.message : "Something went wrong.";
}

/**
 * Stream a completion into onText. Resolves with the full text; rejects with a user-facing Error.
 * @param {{apiKey:string, model:string, system:string, user:string, onText:(t:string)=>void}} opts
 * @returns {{done: Promise<string>, abort: () => void}}
 */
export function streamText(opts) {
  let stream = null;
  let aborted = false;
  const done = (async () => {
    if (!opts.apiKey || !/^sk-ant-/.test(opts.apiKey.trim())) throw new UserFacingError("Add your Anthropic API key (starts with sk-ant-) in the AI settings first.");
    const mod = await loadSdk();
    if (aborted) throw new UserFacingError("Stopped.");
    const Anthropic = mod.default;
    const client = new Anthropic({ apiKey: opts.apiKey.trim(), dangerouslyAllowBrowser: true, maxRetries: 1 });
    const model = MODELS.find((m) => m.id === opts.model) || MODELS[0];
    const params = {
      model: model.id,
      max_tokens: 16000,
      system: opts.system,
      messages: [{ role: "user", content: opts.user }],
      output_config: { effort: "medium" }
    };
    const request = model.fallbacks
      ? { ...params, betas: ["server-side-fallback-2026-07-01"], fallbacks: "default" }
      : params;
    let text = "";
    try {
      stream = client.beta.messages.stream(request);
      for await (const event of stream) {
        if (event.type === "content_block_delta" && event.delta.type === "text_delta") {
          text += event.delta.text;
          opts.onText(text);
        }
      }
      const final = await stream.finalMessage();
      if (final.stop_reason === "refusal") throw new UserFacingError("The model declined this request. Try editing the CV or posting text.");
      if (final.stop_reason === "max_tokens") throw new UserFacingError("The answer was cut off. Try again.");
      return text;
    } catch (err) {
      if (aborted) throw new UserFacingError("Stopped.");
      if (err instanceof UserFacingError) throw err;
      throw new UserFacingError(friendly(Anthropic, err));
    }
  })();
  return { done, abort: () => { aborted = true; if (stream) stream.abort(); } };
}
