# Your first LLM Gateway
## 01 | Start with one idea
You type a question. A model generates an answer. Your gateway is the small program that manages the journey between them.

LLM means Large Language Model: software trained to work with language. A model can generate an answer to a question. Your gateway is not itself a language model.

Imagine a reception desk. You hand over a question. The receptionist checks it, chooses a helper, looks for an answer in a notebook, and asks the helper only if needed. Before handing an answer back, the receptionist checks it too.

In our project, the reception desk is the gateway. The helper is the model. The notebook is the cache. The checking rules are guardrails.

Our three learning questions:
- Routing: which model should handle this question?
- Caching: do we already have a usable answer?
- Guardrails: does this text pass our example rule?

Read this guide in order. After page 4, pause and explain the journey out loud. You do not need to memorize every Python word first.

This guide describes the simplified project. The earlier automatic router, fallback, metrics and authentication are no longer part of this version. Real-model access remains available.

## 02 | The pieces and their names
Frontend: the page you can see in your browser. It contains the question box, route selector and Send request button. It collects your choices and displays the result.

Backend: the Python program doing the work behind that page. It receives the question, performs the checks, chooses a model and manages the cache.

Gateway: the backend's role as an entry point between your page and model access. It controls the request journey rather than generating language itself.

Client: a program asking another program for something. Here the browser is a client of your backend. When the backend asks OpenRouter for an answer, the backend also acts as a client.

Server: a running program that listens for requests. Uvicorn runs our Python web application so a browser can reach it.

FastAPI: the Python web framework we use to define what should happen when a request arrives. Framework means reusable software that supplies a structure for your application.

Provider: a service giving us access to models. We use OpenRouter for real calls. OpenRouter can route a request onward to a model-hosting provider.

Mock: a simulation. In mock mode a Python function makes a pretend answer. It tests our plumbing without contacting an actual language model.

## 03 | How programs talk
API means Application Programming Interface. Think of it as an agreed menu: it tells another program what it can ask for and what data to send.

Endpoint: one address on that menu. Our chat endpoint is /v1/chat. The name v1 is a version label; it does not mean a particular model version.

HTTP is the request-and-response communication protocol used here. Protocol means agreed communication rules. GET asks to retrieve something. POST sends data for processing. Our page uses POST for chat.

Request: the message going to the server. Response: the message coming back. Prompt: the question or instruction inside the request.

JSON is a text format for structured data. The request body is the data carried by the request. This is our whole chat body:
```json
{"prompt": "Explain caching", "route": "fast"}
```
prompt and route are field names, also called keys. "Explain caching" and "fast" are their values. Quotation marks surround text. Curly braces group the fields into one object.

URL means the address of a resource. In http://127.0.0.1:8001/v1/chat, 127.0.0.1 means this computer, 8001 is the port number, and /v1/chat is the path. A port is a numbered doorway into a running service.

localhost is another name for this computer. Our server uses 127.0.0.1 to stay local. /docs opens FastAPI's interactive API documentation.

## 04 | Follow one question all the way
Suppose the server has just started. Its answer notebook is empty. You enter Explain caching and choose fast.

1. The browser sends the question and route as JSON to POST /v1/chat.
2. FastAPI checks the request structure. The prompt must contain 1-4000 characters and the route must be fast or quality. Our function also rejects all-whitespace questions.
3. The input guardrail checks the question for email-like text. Explain caching passes.
4. Routing selects the model assigned to fast. In mock mode that model is mock-fast.
5. The cache searches for the pair (Explain caching, mock-fast). Nothing is saved yet, so this is a cache miss.
6. The gateway asks the selected model. In mock mode, a Python function returns a clearly marked simulated answer.
7. The output guardrail checks that answer. If it passes, the gateway saves it for 60 seconds and returns it.
8. The browser displays the answer and explains what happened.

The six comments in chat() match the important backend stages. FastAPI's request validation happens before chat() runs.
```text
Browser -> validate -> input check -> choose model
                              -> check cache
                      hit: use saved answer
                     miss: ask model
                -> output check -> save -> respond
```

## 05 | Routing: choose the helper
Route means the choice of destination. Routing means turning that choice into the model to call. This version uses manual routing: you choose fast or quality on the page.

The model assignments form a Python dictionary, a collection of named keys and their values. In mock mode:
```python
models = {
    "fast": "mock-fast",
    "quality": "mock-quality"
}
model = models[request.route]
```
If request.route is "quality", models[request.route] looks up that label and returns "mock-quality". That lookup is our router. It does not ask an AI to make the decision.

fast and quality are labels we assigned. They are not proof of speed or accuracy. The simulated models simply return different labels in their answers; they do not demonstrate real reasoning quality.

In real mode the assignments come from FAST_MODEL and QUALITY_MODEL in your environment settings. Both initially point to openrouter/free. That name is a router alias: it asks OpenRouter to select an available free model.

If both labels point to the same model, changing the label does not guarantee a different model or answer. Choose different available :free model IDs later to compare actual models.

An ID is an identifier: a name used by software to refer to something. actual_model in the response records the model name returned by the provider.

## 06 | Caching: keep a temporary notebook
Cache means temporary storage that makes repeated work unnecessary. Our cache stores approved model answers in the Python program's memory. Memory here means RAM used while the program is running.

Cache key means the identifier used to find a saved answer. Ours is a tuple: an ordered group of values.
```python
key = (request.prompt, model)
result = app.state.cache.get(key)
cache_hit = result is not None
```
The exact prompt and requested model are both included. A different model may answer differently, so its answer should not accidentally replace another model's answer.

Cache hit: a usable saved answer was found. Cache miss: there is no usable saved answer. None is Python's value for nothing available; get() returns None on a miss.

TTL means time to live. Our TTL is 60 seconds. After that, the answer expires and is treated as missing. Restarting the server also empties the cache.

Capacity is the maximum number of entries: 100 in this project. At capacity, the oldest inserted key is removed to make room. This is FIFO: first in, first out. We no longer use LRU, which would track the least recently used entry.

This is exact caching: case, punctuation and spaces matter. Similar meanings do not automatically match. If two route labels use the same requested model, the same prompt can share a cache entry.

## 07 | Guardrails: apply one clear rule
A policy is a rule an application chooses to enforce. A guardrail checks whether input or output follows that policy.

Input is text entering the model journey. Output is text produced by the model. Our demonstration policy blocks text that looks like an email address.
```text
Explain caching              -> passes input check
Contact learner@example.com  -> blocked
```
A regex, short for regular expression, is a pattern used to search text. re.search() checks whether our email-like pattern appears anywhere in a string. A string is a text value.

The input check runs before routing and cache lookup. A rejected question never reaches the model. The output check runs before returning or saving an answer. Saved answers are checked too.

If a model produces blocked output, that answer is not cached. Otherwise the same rejected answer could be handed to later requests.

This rule is only a teaching example. False positive means blocking something that should have been allowed. False negative means allowing something the rule should have blocked. Regex checks can do both. They do not detect every form of personal information or every harmful instruction.

Validation is a different kind of check: it asks whether data has the required shape and values. For example, an unknown route fails validation; an email-like prompt fails our content policy.

## 08 | Ask a real model
Set GATEWAY_PROVIDER=openrouter in your local .env file and add OPENROUTER_API_KEY. Restart the server after changing settings.

An API key is a secret credential letting the backend use a provider account. It is not the model itself and not a prompt. Never put the real key in chat, browser code, screenshots or Git.

An environment variable is a named setting supplied to a program. .env is a local text file holding settings. python-dotenv is the dependency that loads those settings. An existing environment variable takes priority over the file.

ask_model() in providers.py translates our request into OpenRouter's API format. That translation is often called an adapter. httpx is the Python library sending the HTTP request.

An Authorization header carries the API credential. A header is extra information sent alongside an HTTP request. The secret is sent only from our backend to OpenRouter, not from our page to the model service.

A token is a small piece of text processed by a language model. It is not always a whole word. max_tokens=512 caps the requested output length in tokens. temperature=0 asks for less random generation; it does not guarantee identical answers.

timeout=30 limits HTTP waiting operations; it is not a guaranteed 30-second total deadline. Quota means an account usage allowance. A free model may be unavailable or rate-limited. Our project accepts free routes only, but cannot promise availability. Real prompts leave your computer and reach external services.

## 09 | Read the response without guessing
An example mock response looks like this:
```json
{
  "answer": "[Simulated mock-fast] You asked: Hi",
  "actual_model": "mock-fast",
  "route": "fast",
  "model": "mock-fast",
  "cache_hit": false,
  "simulated": true
}
```
answer is the returned text. actual_model is the model name reported by the provider; for the mock it is the assigned mock name.

route is your chosen label. model is the requested model ID or router alias. In real mode, model may say openrouter/free while actual_model names the model OpenRouter selected.

cache_hit tells you whether this request reused a saved answer. false means it had to ask the model. true means it found an answer and skipped the model call.

simulated tells you whether the answer came from our pretend function. true means mock mode. false means the real-provider path produced the response.

Boolean means a true-or-false value. JSON writes these values as true and false. Python writes them as True and False.

The playground turns these fields into sentences under What happened? The expandable response fields show the underlying data. Read the sentences first, then match them to these names.

## 10 | Python words you will see
Variable: a name holding a value, such as model = "mock-fast". Assignment uses = to store a value. Equality uses == to compare values.

Function: a named set of instructions. def defines one. Calling a function runs it. In check_text(request.prompt), request.prompt is the argument: the value passed into the function. A parameter is the receiving name in its definition.

return sends a result back to the caller. if runs a branch only when its condition is true. not reverses a true/false condition. is None checks whether there is no value.

Dictionary: key/value storage such as models. Tuple: an ordered group such as (prompt, model). Class: a definition for creating objects. An object holds data and behavior; AnswerCache() creates one cache object. self refers to that particular object inside its methods. A method is a function attached to an object.

Import: bring in code from another module. A module is a Python file. A package is a group of modules; gateway is our package. A dependency is an outside package our project needs, such as FastAPI.

try/except handles an exception: a signal that something failed. raise creates that signal. HTTPException converts a problem into an HTTP error response. ProviderError is our own error type for provider failures.

A lock lets only one thread access a protected block at a time. Threads are concurrent paths of execution. with self.lock protects individual cache operations. It does not stop two simultaneous cache misses from each calling the model.

## 11 | Read main.py in order
ChatRequest is our request schema: the expected structure of incoming data. BaseModel and Field come from Pydantic, the validation library used with FastAPI. Literal limits route to the named allowed text values.

create_app() builds the application, loads settings, prepares model assignments and creates the cache. app.state holds objects shared by requests in this one application process. A process is one running instance of a program.

@app.post("/v1/chat") is a decorator: a line attaching behavior to the function below it. This one registers chat() to handle POST requests at that path. @app.get works the same way for GET.

Inside chat(), follow the numbered comments:
```python
# 1. Check the input
check_text(request.prompt)
# 2. Route
model = models[request.route]
# 3. Cache
key = (request.prompt, model)
result = app.state.cache.get(key)
```
Then a miss triggers app.state.generate(...). This is the function that asks the configured provider. A lambda is just a short way to define a small function; here it supplies the provider and API key settings.

Finally check_text(result["answer"]) checks output. save() stores approved answers. return creates the response dictionary. **result means copy that dictionary's fields into the new dictionary.

Do not read the whole program at once. First identify these six stages; then inspect the helper called by each stage.

## 12 | Files, setup and commands
gateway/main.py: the request flow. gateway/core.py: the email rule and cache. gateway/providers.py: simulated and real model access. gateway/static/index.html: the browser page. tests/test_gateway.py: behavior checks.

HTML structures a web page. CSS controls its appearance. JavaScript handles the Send button and updates the page. fetch() is the browser function that sends the API request. These are all in index.html; start with Python before studying them.

pyproject.toml describes the package and its dependencies. .gitignore tells Git which local files to leave out. Git tracks source-code changes. Your .env is ignored so it should not be committed. The .venv folder contains an isolated Python environment for this project.

In PowerShell, run these from the project folder:
```text
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m uvicorn gateway.main:app --host 127.0.0.1 --port 8001
```
python -m runs a Python module. pip installs packages. -e means editable installation: local code edits are used without reinstalling the project. [dev] includes the testing tools. gateway.main:app tells Uvicorn which application to serve.

Open http://127.0.0.1:8001. Ctrl+C stops the server. Restart after edits because this command does not enable automatic reload. Copy .env.example to .env only if you do not already have .env.

## 13 | Errors, tests and boundaries
Status code means the number describing an HTTP result. 200 means success. 400 means our input content rule rejected the question. 422 means the request failed validation, such as a blank prompt or unknown route.

429 means the upstream service reported a usage or capacity limit. 502 means an upstream answer failed, was unreadable, or was blocked by the output rule. 503 means provider access is not configured or was rejected. 504 means the provider timed out.

An error does not automatically mean your code is broken. Read the message: a missing key needs configuration; a quota error may need waiting. Our backend hides raw provider error bodies so they do not accidentally reveal sensitive data.

A test checks a promised behavior. pytest is our test runner. An assertion states what must be true. We use fake provider responses so tests need no live model account. Run:
```text
.\.venv\Scripts\python.exe -m pytest -q
```
Important boundaries: this is a local single-user project, not a public service. There is no gateway authentication, automatic routing, fallback, distributed cache or metrics endpoint in this simpler version. Fallback means trying another model when the first one fails; we removed it to keep the journey short.

Each running server process has its own cache. A distributed cache would share storage across processes or machines. We do not need that yet. The optional Dockerfile packages the app into a container, but Docker is not needed for these lessons.

## 14 | Try it, predict it, explain it
Experiment A: in mock mode, send Explain caching using fast twice within 60 seconds. Prediction: the first request misses and asks mock-fast; the second hits and skips the model. The gateway still checks input and output on the second request.

Experiment B: switch the same question to quality. Prediction in mock mode: a miss, because mock-quality is a different model. In real mode both labels may point to the same router alias, so a hit is possible.

Experiment C: send Contact learner@example.com. Prediction: an input error before routing or provider work. No new answer is saved.

Experiment D: send a permitted question, wait more than 60 seconds, then repeat it. Prediction: a miss because its saved answer has expired.

Experiment E: restart the server and repeat a previous question. Prediction: a miss because the notebook lived in the stopped process's memory.

Explain these in your own words: routing chooses a destination; caching reuses previous work; guardrails enforce a chosen rule. The model writes the answer, while the gateway controls the journey.

Read next: main.py's chat() function, then core.py's get() and save(), then providers.py's ask_model(). Learn the interface before the internals of every helper.

References for later reading: FastAPI first steps at https://fastapi.tiangolo.com/tutorial/first-steps/ ; OpenRouter free routing at https://openrouter.ai/docs/guides/routing/routers/free-router ; provider limits at https://openrouter.ai/docs/api/reference/limits . Check current availability on the provider's site before choosing real model IDs.
