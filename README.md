# Flaxon Inertia

<p align="center">
  <img src="https://raw.githubusercontent.com/aldanedev-create/Flaxon-Backend-Framework/main/assets/flaxon.png" alt="Flaxon Logo" width="200"/>
</p>

<p align="center">
  <a href="https://pypi.org/project/flaxon/"><img src="https://img.shields.io/pypi/v/flaxon.svg" alt="PyPI version"></a>
  <a href="https://github.com/aldanedev-create/Flaxon-Backend-Framework/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License: MIT"></a>
  <a href="https://github.com/astral-sh/ruff"><img src="https://img.shields.io/badge/code%20style-ruff-000000.svg" alt="Code style: ruff"></a>
</p>

**Inertia.js** integration plugin for Flaxon framework.

## Contents

- [Installation](#installation)
- [Usage](#usage)
- [Frontend (React)](#frontend-react)
- [Props](#props)
- [Forms, flash and errors](#forms-flash-and-errors)
- [Configuration](#configuration)
- [CSRF protection](#csrf-protection)
- [Server-side rendering](#server-side-rendering)
- [Testing](#testing)
- [Production notes](#production-notes)
- [Upgrading from 0.1.0](#upgrading-from-010)

## Installation

Requires Python 3.11+ and Flaxon 0.4.x.

```bash
git clone https://github.com/Flaxon-Labs/flaxon-inertia.git
cd flaxon-inertia
pip install .
```

## Usage

```python
import os
from flaxon import Flaxon, Request
from flaxon_inertia import InertiaPlugin, lazy

app = Flaxon("my-app")
inertia = InertiaPlugin(
    root_template="templates/app.html",
    asset_version="1",  # change on every deploy
    csrf_secret=os.environ["CSRF_SECRET"],
    # secure_cookies=False,  # local HTTP development only
).init_app(app)

@app.get("/")
async def home(request: Request):
    return await inertia.render("Home", {"stats": lazy(load_stats)}, request)

@app.post("/items")
async def create(request: Request):
    data = await request.json()
    if not data.get("name"):
        return inertia.redirect(request, "/", errors={"name": "Name is required"})
    return inertia.redirect(request, "/", flash={"success": "Saved"})
```

`templates/app.html` (put your own script tag after the placeholder):

```html
<!doctype html>
<html>
<head><meta charset="utf-8">{{ inertia_head }}</head>
<body>{{ inertia_body }}<script src="/static/app.js"></script></body>
</html>
```

The plugin writes page data to a `data-page` attribute, which `@inertiajs/react@2` reads.
The usage example assumes you define `load_stats`.

## Frontend (React)

```bash
npm install react@18 react-dom@18 @inertiajs/react@2
npm install -D esbuild
```

`frontend/main.jsx`:

```jsx
import { createRoot } from 'react-dom/client'
import { createInertiaApp } from '@inertiajs/react'
import Home from './pages/Home'

const pages = { Home }

createInertiaApp({
  resolve: name => pages[name],
  setup({ el, App, props }) {
    createRoot(el).render(<App {...props} />)
  },
})
```

`frontend/pages/Home.jsx`:

```jsx
import { useForm } from '@inertiajs/react'

export default function Home({ flash, errors }) {
  const form = useForm({ name: '' })

  return (
    <form onSubmit={e => { e.preventDefault(); form.post('/items') }}>
      {flash.success && <p role="status">{flash.success}</p>}
      <input aria-label="Name" value={form.data.name}
             onChange={e => form.setData('name', e.target.value)} />
      {errors.name && <p role="alert">{errors.name}</p>}
      <button disabled={form.processing}>Save</button>
    </form>
  )
}
```

Build it, then serve the folder from your Flaxon app with
`app.mount_static("/static", "static")`:

```bash
npx esbuild frontend/main.jsx --bundle --minify --jsx=automatic \
  --define:process.env.NODE_ENV='"production"' --outfile=static/app.js
```

## Props

| Kind | Example | When it is computed |
| --- | --- | --- |
| Value | `"title": "Home"` | Sent as is |
| Callable | `"user": get_user` | When included in a response; may be `async` and may take `request` |
| Lazy | `"stats": lazy(load_stats)` | Only when a partial reload asks for it |

Request a lazy prop from React with `router.reload({ only: ['stats'] })`.
Props must be JSON serializable.

Share props with every page:

```python
from flaxon_inertia import share

@share("app_name")
def app_name():
    return "My App"
```

`@share` is global to the process. Use `InertiaPlugin(shared_data={...})` for
props belonging to one app. Page props override shared props with the same name.
`flash` and `errors` are reserved.

## Forms, flash and errors

Finish every write with `inertia.redirect(request, url, flash=..., errors=...)`.
It returns a 303 redirect. The messages appear in the next page's `flash` and
`errors` props, once. For external sites use a normal link.

## Configuration

Pass options to `InertiaPlugin(...)`:

| Option | Default | Environment variable |
| --- | --- | --- |
| `root_template` | `templates/app.html` | `INERTIA_ROOT_TEMPLATE` |
| `asset_version` | `1.0.0` (or `ASSET_VERSION`) | `INERTIA_ASSET_VERSION` |
| `csrf_secret` | off | `INERTIA_CSRF_SECRET` |
| `secure_cookies` | `True` | `INERTIA_SECURE_COOKIES` |
| `flash_key` | `inertia_flash` | `INERTIA_FLASH_KEY` |
| `ssr_enabled` | `False` | `INERTIA_SSR_ENABLED` |
| `ssr_host` | `localhost` | `INERTIA_SSR_HOST` |
| `ssr_port` | `13714` | `INERTIA_SSR_PORT` |
| `ssr_timeout` | `5.0` | `INERTIA_SSR_TIMEOUT` |

Environment variables are read when no `config` object is given; keyword options
override them. `InertiaPlugin.from_config(app.config)` reads the same
`INERTIA_*` names from a mapping. The template path is resolved from the current
working directory, so pass an absolute path if you start the app elsewhere.

## CSRF protection

Set `csrf_secret` to a long random value, shared by all workers:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Inertia sends the token automatically. A missing or expired token is rejected. Non-Inertia requests get a 403.

## History and sign out

Without history encryption, Back can show private pages after sign out.

```python
inertia = InertiaPlugin(encrypt_history=True).init_app(app)

# in your logout handler
request.session.clear()
return inertia.redirect(request, "/login", clear_history=True)
```

Encryption needs HTTPS or localhost, and `@inertiajs/react@2`.

## Expired CSRF tokens

A rejected Inertia request is redirected back with a fresh token,
`errors.csrf` and `flash.error`, so the user can submit again.

## Other helpers

- `inertia.back(request, flash=..., errors=...)` returns to the previous page.
- `inertia.location(request, url)` leaves the Inertia app, for external URLs.

## Server-side rendering

Set `ssr_enabled=True` and run an Inertia SSR server that answers
`POST /render`. See the [Inertia SSR guide](https://inertiajs.com/server-side-rendering).
If it fails, the page is rendered in the browser and a warning is logged.

## Testing

```bash
pip install -e ".[dev]"
pytest
```

## Production notes

- Flash and errors use Flaxon sessions. With several workers or servers, configure a shared session store.
- The default session cookie and CSRF cookie need HTTPS.
- CSRF tokens last one hour and are refreshed on every Inertia page response.
- CSRF protection applies to every unsafe request in the app, including non-Inertia API routes.
- SSR is optional (`ssr_enabled=True`) and falls back to client rendering on failure.
- Authentication, authorization, input validation and rate limiting are your app's job.

## Upgrading from 0.1.0

- Call `init_app(app)` rather than the un-awaited `load_plugin`.
- `await inertia.render(component, props, request)` replaces the static `inertia.render`.
- `inertia.redirect(request, url, flash=...)` now takes the request.
- Use `{{ inertia_body }}` in the root template.
- Errors in shared props are no longer silently turned into `null`.

## Contributing

Fork the repository

Create a feature branch

Add tests for new features

Ensure all tests pass

Submit a pull request

## License

MIT License - See LICENSE file for details.

## Support

📚 Documentation

🐛 Issue Tracker

💬 Discussions

🌐 Inertia.js Website

## Related Plugins

flaxon-sentry - Sentry error tracking

flaxon-oauth-google - Google OAuth authentication

