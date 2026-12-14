# LLM Gateway: execution walkthrough
## 01 | Before a request exists
This guide follows the simplified code as it runs. It is an execution walkthrough, not a vocabulary guide. File references and line numbers refer to this version of the project.

Start command: Uvicorn imports gateway.main and looks for the object named app. At main.py line 88, app = create_app() executes once for this application instance.

Inside create_app(), settings are loaded, provider mode is selected, and a model-assignment dictionary is created. We will trace mock mode so no credentials or network service are needed:
```python
provider = "mock"
models = {"fast": "mock-fast", "quality": "mock-quality"}
app.state.cache = AnswerCache()  # answers starts as {}
```
The cache is created OUTSIDE chat(). That is why it survives between requests. Creating it inside chat() would produce an empty notebook every time, so repeated requests would never hit it.

app.state.generate is a small function that calls ask_model() with the startup provider and key settings already supplied. It does not call a model at startup. It prepares a function to call later.

The @app.get and @app.post lines register handlers. They tell FastAPI which function to run for each incoming path and method. Defining chat() does not execute its body.

Opening / runs home(), returning index.html. The page then requests /health. Neither operation asks a model or fills the cache. A chat journey begins only when you click Send request.

Distinguish startup state from request state: models and app.state.cache are shared within this application process; request, key, result and cache_hit are local variables created for each chat call.

## 02 | Browser to chat(): the handoff
For the worked example, enter Hi and choose fast. index.html's submit listener prevents a normal form navigation and calls fetch(). The request it sends is equivalent to:
```text
POST /v1/chat
Content-Type: application/json

{"prompt": "Hi", "route": "fast"}
```
This contains your text and chosen route. There is no model answer yet. The browser waits for the backend's response.

FastAPI first parses the JSON and validates it against ChatRequest (main.py lines 16-18). It constructs an object with request.prompt = "Hi" and request.route = "fast". If route is omitted, its default is fast.

If the prompt is missing or too long, or route is auto, validation returns HTTP 422 before chat() executes. No input policy, routing lookup, cache lookup or model call happens. An all-space prompt passes the length check but is separately rejected at chat() lines 51-52.

For a valid request, execution enters chat() at line 49. check_text(request.prompt) calls core.py lines 8-11. It searches for email-like text. For Hi it finds none and returns normally.

For a@example.com it raises ValueError. The except block translates that into HTTP 400. Raising the HTTP exception exits chat() immediately: later lines do not run. The browser receives the error and displays it.

The same check_text() helper will be called a second time later, with the model's answer instead of the question. Same function, different point in the journey.

## 03 | First request: resolve and miss
Assume no previous request has populated the cache. We have reached main.py line 59:
```python
model = models[request.route]  # models["fast"]
# model now equals "mock-fast"
key = (request.prompt, model)
# key now equals ("Hi", "mock-fast")
result = app.state.cache.get(key)
cache_hit = result is not None
```
Routing here is one dictionary lookup. It maps the route label you selected to a concrete requested model ID. It is not automatic task analysis.

get(key) moves execution into AnswerCache.get() in core.py. The lock protects the dictionary access. key is not in self.answers, because self.answers is {}. The method returns None.

Back in chat(), result is None. Therefore cache_hit becomes False. That value records where this request's answer came from; it does not later change to True just because we save an answer.

The next condition, if result is None, is true. Execution enters the provider block at lines 67-69:
```python
result = app.state.generate("Hi", "mock-fast")
```
The prepared function forwards to ask_model(prompt, model, provider, api_key) in providers.py. In mock mode ask_model() immediately returns:
```python
{
    "answer": "[Simulated mock-fast] You asked: Hi",
    "actual_model": "mock-fast"
}
```
result now holds a dictionary, not None. The answer was generated, but it is NOT yet approved or cached. Execution returns from the helper to chat(), which continues at the output check.

## 04 | Approve, save, return, display
main.py line 75 runs check_text(result["answer"]). Our mock answer has no email-like text, so the check returns normally. If it raised ValueError, chat() would return HTTP 502 and skip save().

At line 80, cache_hit is still False. Therefore not cache_hit is true and save(key, result) runs. In core.py, save() stores an expiry and the approved result dictionary:
```python
# Illustrative clock reading: 1000.0
self.answers = {
    ("Hi", "mock-fast"): (
        1060.0,
        {"answer": "[Simulated mock-fast] You asked: Hi",
         "actual_model": "mock-fast"}
    )
}
```
The numbers are illustrative readings from a monotonic clock, not calendar timestamps. The expiry is the current reading plus 60 seconds. The actual program's numbers will differ.

At line 82, return builds the response. **result copies the saved answer and actual_model fields. route, model, cache_hit and simulated are added for this particular request. The cache itself holds only the result dictionary, not those added fields.

FastAPI serializes the dictionary into JSON and sends HTTP 200. Serialization means turning the Python structure into a form that can travel over HTTP.

The browser awaits response.json(), reads answer into the Answer area, and uses cache_hit to write the explanation. It uses textContent, so model text is displayed as text rather than interpreted as page markup.

The first response says cache_hit: false because the request started with a miss. Saving at the end does not retroactively make it a hit.

## 05 | Repeat: what gets skipped?
Send the identical Hi / fast request before its expiry. This is a new chat() invocation with new local variables, but the SAME app.state.cache object.

Validation and input policy run again. Routing again resolves fast to mock-fast. The key is again ("Hi", "mock-fast"). get() finds the saved pair, reads its expiry and compares the current clock with that expiry.

If the current reading is 1001.0 and expiry is 1060.0, the answer is still usable. get() returns its saved result dictionary. Back in chat(), result is not None, so cache_hit = True.
```python
if result is None:      # False: skip provider block
    result = ...

check_text(result["answer"])  # Still runs

if not cache_hit:       # False: skip save block
    app.state.cache.save(key, result)
```
No provider call occurs. The output rule still checks the cached answer. The response is built again and reports cache_hit: true.

Important detail: we do not save again on a hit. Repeating the request therefore does not extend its TTL. Its original expiry remains 1060.0. This is fixed expiry from insertion, not sliding expiry from last use.

At or after 1060.0, get() deletes the expired entry and returns None. The normal miss path runs again. A newly approved answer is saved with a new expiry.

If you change route to quality in mock mode, the key becomes ("Hi", "mock-quality"), producing a miss. In real mode both route labels initially use the same alias, so switching labels alone can produce a hit. The key contains the requested model, not the route label or eventual actual_model.

## 06 | Real provider: the extra hop
Switching to openrouter mode changes the settings and the implementation reached by ask_model(). It does not change the ordering inside chat(). Model selection and local cache lookup still happen before any external request.

On a miss, ask_model() checks for a key, then httpx.post() sends a request to OpenRouter. The request has a Bearer credential in its Authorization header and a provider-specific body:
```python
{
    "model": "openrouter/free",
    "messages": [{"role": "user", "content": "Hi"}],
    "max_tokens": 512,
    "temperature": 0
}
```
The local API used prompt and route. The provider API uses model and messages. providers.py performs that translation. OpenRouter may select a concrete model behind the free router alias.

When an upstream response arrives, ask_model() reads choices[0].message.content as the answer and model as actual_model. It rejects missing, empty or non-text values. On success it returns the same two-field result dictionary used in mock mode.

Execution resumes in chat(): output check, save approved result, return. A future local cache hit skips this entire external hop.

Missing key becomes HTTP 503. Provider quota errors become 429. Connection or unreadable-response errors become 502; timeouts become 504. ProviderError travels back to chat(), where its except block returns a sanitized HTTP error. These failures do not reach the cache save step.

There is no retry or fallback in this version. A failed call returns an error. A synchronous chat() handler runs through FastAPI's worker-thread machinery, so the blocking HTTP helper does not run directly on the main asynchronous event loop. Cache locks cover only get/save, not the external model wait.

## 07 | Branches and state changes
Use these paths to reason about the code. An early error stops execution; it does not continue to the next stage.
```text
Malformed/schema-invalid request
  -> validation error 422; chat() never starts

Email-like question
  -> input rule fails -> 400; no lookup or model call

Valid question + live cache entry
  -> output check -> return; no model call or save

Valid question + no usable entry
  -> model -> output check -> save -> return

Model answer violates rule
  -> output check fails -> 502; no new answer saved

Provider call fails
  -> provider error response; no output check or save
```
At 100 entries, save() evicts the oldest inserted key when a new key needs room. Reading an entry does not move it to the end. Expired entries are deleted when accessed; they are not removed by a background cleanup job. Memory remains bounded by the entry capacity.

If a cached answer fails the output rule, this code blocks it but does not delete it immediately. It stays until expiry or eviction. A stronger future design could explicitly invalidate it.

Two simultaneous identical requests can both miss and call the model. The lock makes individual dictionary operations safe; it does not combine lookup, model call and save into one indivisible operation. Deduplicating simultaneous calls is a separate feature to learn later.

Restarting the server creates a new cache. Multiple server processes create separate caches. All examples here assume one local application process.

## 08 | Watch the flow execute
Run the included trace script from the project folder:
```text
.\.venv\Scripts\python.exe scripts/trace_flow.py
```
It runs the actual FastAPI handler in-process through TestClient. It is not a browser or a listening network server. It wraps the real policy, cache and mock provider functions to print their execution. No key is used and no real model is called.

The script controls the cache clock instead of making you wait. These are the six cases and their expected observations:
```text
A t=0:  Hi / fast -> MISS -> provider -> SAVE
B t=1:  Hi / fast -> HIT  -> no provider or SAVE
C t=2:  Hi / quality -> MISS -> provider -> SAVE
D t=3:  email-like prompt -> input error 400
E t=61: Hi / fast -> expired -> MISS -> provider
F t=62: route auto -> schema error 422
```
For case A, the log order is: text policy for input, resolved key and MISS, PROVIDER CALL, text policy for output, Cache SAVE, HTTP response. For case B, the provider and save lines disappear. For D, execution stops after the input policy line. For F, even that line is absent because validation occurs before chat().

Read the output beside main.py lines 49-83. Point to the condition that selects each branch. Then inspect core.py get() and save() to explain the state change, not just the returned answer.

Understanding check: after A, what exact key exists? Why is B a hit but C a miss? Does B extend the expiry? Why does D not create an entry? Which statements never execute for F?

Answers: ("Hi", "mock-fast"); B matches that key and C uses mock-quality; hits do not save again; D stops before routing; all statements inside chat() are skipped for F.
