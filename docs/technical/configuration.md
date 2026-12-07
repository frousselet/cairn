# Configuration

Cairn reads its entire configuration from the environment. `.env.example` is the
template : copy it to `.env` and edit. Nothing is configured in a database table
that an operator needs to reach before first boot, and nothing needs a rebuild.

The exhaustive list, generated from the settings modules themselves, is
[reference/generated/settings.md](../reference/generated/settings.md). This page
covers what to think about rather than what exists.

## The four you must not leave alone

| Variable | Why |
| --- | --- |
| `SECRET_KEY` | Signs sessions, password-reset links and Trust Center download links. The shipped default is a public placeholder; a deployment that kept it could have its sessions forged, so **Cairn refuses to start with a placeholder key once `DEBUG` is off**. Generate 50+ random characters : `python -c "import secrets; print(secrets.token_urlsafe(64))"`. |
| `DEBUG` | Off by default, and must stay off in production : left on, a crash returns a full traceback page including settings and local variables. Development turns it on (`.env.example` does, and so does `core.settings_local`). |
| `ALLOWED_HOSTS` | The hostnames the application answers on. A wildcard reopens the Host-header attacks Django's check exists to close. |
| `POSTGRES_PASSWORD` | The compose file ships `postgres/postgres`. |

## Backing services

PostgreSQL and Redis are both required. Redis is not a cache you can skip : it
carries the Channels layer and the cross-worker locks, and the reasons are in
[architecture.md](architecture.md#redis-is-not-optional).

```bash
POSTGRES_DB=cairn
POSTGRES_USER=cairn
POSTGRES_PASSWORD=<generated>
POSTGRES_HOST=db
POSTGRES_PORT=5432
REDIS_HOST=redis
REDIS_PORT=6379
```

## Behind a reverse proxy

Cairn trusts `X-Forwarded-Proto` (`SECURE_PROXY_SSL_HEADER`), so the proxy must
set it and must not let a client forge it.

```bash
FORWARDED_ALLOW_IPS=*   # whose X-Forwarded-* headers the server believes
```

The image believes the forwarding headers of whoever connects (`*`), which is
right when only the proxy can reach the container. If the application's port
is reachable any other way, set `FORWARDED_ALLOW_IPS` to the proxy's address :
otherwise a direct caller chooses the client address written in the access log
and whether its request counts as HTTPS.

```bash
ALLOWED_HOSTS=grc.example.com
CSRF_TRUSTED_ORIGINS=https://grc.example.com
SITE_URL=https://grc.example.com
```

`SITE_URL` is what makes links in notification and invitation emails absolute.
Leave it empty and the links are relative, which means they do not work in a
mail client.

## HTTPS hardening

An instance is meant to be reached over HTTPS, and with `DEBUG` off it assumes
so : the session and CSRF cookies are only sent over an encrypted connection.
A reverse proxy terminating TLS in front of the application is enough. Opened
over plain http, the sign-in page says that signing in requires HTTPS, since
the browser would otherwise drop the session cookie without a word.

```bash
SESSION_COOKIE_SECURE=True    # default outside DEBUG
CSRF_COOKIE_SECURE=True       # default outside DEBUG
SESSION_COOKIE_AGE=43200      # seconds a session lasts from sign-in (12 hours)
```

Set the two cookie flags to `False` only for an instance deliberately reached
without TLS, on a network you answer for : a session cookie sent in clear can
be taken over by anyone on the path. (`http://localhost` is treated as secure
by Chrome and Firefox, so a local trial of the image works as is; Safari needs
the flags off or a certificate.)

A session ends twelve hours after sign-in, whatever the activity : a working
day, so that a forgotten or stolen session closes by itself. Raise
`SESSION_COOKIE_AGE` if that is too short for you; passkeys make signing in
again a matter of seconds.

Two more flags stay opt-in, because turned on too early they lock a host out :

```bash
SECURE_SSL_REDIRECT=True
SECURE_HSTS_SECONDS=31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS=True
SECURE_HSTS_PRELOAD=True
```

Turn the redirect on once the proxy forwards `X-Forwarded-Proto` (otherwise it
loops), then HSTS, checking that you can still sign in between each step. HSTS
deserves a pause : a browser remembers it for the whole `max-age` even after
you unset the header, so a wrong value locks your own users out of an HTTP
fallback for a year. Start with a short `SECURE_HSTS_SECONDS` (say 300),
confirm, then raise it.

Run `python manage.py check --deploy` to have Django audit the result.

## Email

Notifications, invitations and password resets go out by email. Under `DEBUG`
the console backend prints them instead, so no SMTP is needed in development.

```bash
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.example.com
EMAIL_PORT=587
EMAIL_HOST_USER=cairn@example.com
EMAIL_HOST_PASSWORD=<secret>
EMAIL_USE_TLS=True
DEFAULT_FROM_EMAIL=cairn@example.com
```

## Passkeys

`WEBAUTHN_RP_ID` and `WEBAUTHN_ORIGIN` are derived from the request when unset,
which is correct for a single-domain deployment. Set them explicitly behind a
proxy that rewrites the host, otherwise the browser refuses the credential
because the relying-party id does not match what it sees.

## Trust Center on its own domain

Setting `TRUST_CENTER_HOST` turns on host isolation : on that hostname only the
public Trust Center is reachable, and the application, the admin and the
internal API return 404. Add the host to `ALLOWED_HOSTS` and its https origin to
`CSRF_TRUSTED_ORIGINS`.

```bash
TRUST_CENTER_HOST=trust.example.com
TRUST_CENTER_DOWNLOAD_TTL=604800
```

## Ask Cairn

Off by default, and deliberately so : enabling it sends the question text and
the compact record fields used for routing to the configured provider. Choose
the provider with that in mind; `ollama` keeps everything on your own
infrastructure.

```bash
AI_ASSISTANT_ENABLED=True
AI_ASSISTANT_PROVIDER=mistral      # or openai, anthropic, ollama
AI_ASSISTANT_API_KEY=<secret>
AI_ASSISTANT_MODEL=mistral-small-latest
```

Provider setup, model guidance and the data-egress detail are in the
[assistant specification](../specs/assistant/README.md). The tuning knobs
(timeouts, tool rounds, record caps, token ceiling) are listed in the
[generated settings reference](../reference/generated/settings.md); their
defaults are conservative on purpose, so a slow provider degrades the command
palette rather than the whole application.

## Logging

```bash
LOG_LEVEL=INFO          # DEBUG, INFO, WARNING or ERROR, for the whole application
LOG_LEVEL_SQL=WARNING   # set to DEBUG to log every SQL statement (verbose)
```

Everything is written to the console (stderr), where the container runtime
collects it, in production as under `DEBUG`. That includes the traceback of an
unhandled request error : the user sees the error page, the operator finds the
cause in the log.

## Files and backups

```bash
MEDIA_ROOT=/app/media     # uploaded files : evidence artefacts, filed documents
BACKUP_DIR=/app/backups   # where `manage.py backup` writes its archives
```

Both default to a directory beside the code, and both must outlive the
container : mount a volume on the first and a host directory on the second.
The backup and restore procedure is in [Operations](operations.md#backups).

## Maps

```bash
MAP_TILE_URL=             # empty (default) : no map. e.g. https://tile.openstreetmap.org/{z}/{x}/{y}.png
MAP_TILE_URL_DARK=        # tiles for the dark theme
MAP_TILE_ATTRIBUTION=...  # credit line (HTML)
```

The scope, site and supplier pages can show their location on a map. **Maps
are off by default** : the tiles are fetched by the reader's browser straight
from the provider, which therefore learns who is looking at which place.
Nothing leaves a browser until you name a provider. OpenStreetMap's own tile
service (`https://tile.openstreetmap.org/{z}/{x}/{y}.png`) needs no account and
suits moderate use with visible attribution; any XYZ tile provider works, with
its key in the URL when it needs one. Without `MAP_TILE_URL_DARK` the same
tiles are dimmed under the dark theme. Whatever the provider, the tiles are
desaturated so the map stays a backdrop.

```bash
MAP_GEOCODER_URL=         # empty (default) : no geocoding. e.g. https://photon.komoot.io/api/
```

A geocoder, a [Photon](https://github.com/komoot/photon)-compatible API, can be
called by the browser in two cases : when a map has to place a site or a
supplier that has an address but no coordinates, and when someone types in an
address field (type-ahead). **The address is sent to that service**, so it is
off by default : the maps then only place what has a latitude and a longitude,
and address fields have no type-ahead. Point `MAP_GEOCODER_URL` at an instance
you host, or at Photon's public one, to turn it on.

Both origins are the only ones the [Content Security
Policy](security.md#content-security-policy) lets a page reach, and they follow
these settings.

## Content Security Policy

```bash
CSP_MODE=enforce   # enforce (default), report or off
```

`enforce` makes the browser refuse what the policy does not allow. `report`
sends it as report-only (nothing blocked, violations in the browser console),
to diagnose an instance behind a proxy that rewrites pages. `off` sends no
policy. See [security](security.md#content-security-policy) for what the
policy contains.

## What the instance calls out to

Two knobs, both defaulting to on, both about traffic leaving the instance.

```bash
VENDOR_ASSETS_AUTO_DOWNLOAD=True   # mirror the front-end libraries when missing
UPDATE_CHECK_ENABLED=True          # let the About modal ask GitHub for the latest release
```

`VENDOR_ASSETS_AUTO_DOWNLOAD` is a **setup-time** call, not a runtime one : the
front-end libraries are always served from `static/vendor/`, and this only says
whether a launch that finds them missing may fetch them. A Docker image already
has them. Set it to `False` when the files are placed by your own build or
image, and the instance will never reach out.

`UPDATE_CHECK_ENABLED` is the only call the *running* interface can make. It
fires when someone opens the About modal, never on a page load; it asks GitHub
for the latest release of the Cairn repository and caches the answer for six
hours across all workers. Nothing about the instance is sent : it is a plain
read of a public endpoint. Set it to `False` where policy forbids the
application originating outbound traffic at all.

A third call is off by default : once `MCP_EMA_ISSUER` names an identity
provider, the server fetches its signing keys when one of its assertions
arrives (see [Enterprise Managed Auth](#enterprise-managed-auth)).

A fourth is off by default too : the [webhooks](#webhooks), which send the
events of the records to the addresses your users subscribe.

A fifth is off by default as well : once `SSO_OIDC_ISSUER` names an OpenID
Connect provider, the server calls it at each sign-in through it (see
[Single sign-on](#single-sign-on)). SAML makes the server call nobody.

## Webhooks

```bash
WEBHOOKS_ENABLED=False                  # True : the events are written and sent
WEBHOOKS_ALLOW_HTTP=False               # True : an http:// address is accepted
WEBHOOKS_ALLOW_PRIVATE_NETWORKS=False   # True : a private or local address is accepted
WEBHOOKS_TIMEOUT_SECONDS=10             # how long an attempt waits for the receiver
WEBHOOKS_POLL_SECONDS=5                 # seconds between two passes of the worker
WEBHOOKS_RETENTION_DAYS=30              # days a delivered or failed delivery is kept
```

A webhook POSTs a signed event to an address on every creation, update,
deletion and lifecycle transition of a record its owner may read
([specification](../specs/governance/webhooks.md)). **Off by default** : with
`WEBHOOKS_ENABLED` off no event is written and **nothing leaves the
instance**, whatever is subscribed. Turned on, the server itself calls the
addresses, with the reference, the name of the record and the name of the
person who changed it : the receiver reads the rest through the REST API.

Each server process runs the worker in a thread; `python manage.py
deliver_webhooks` runs one pass from a command. Every address is checked before
each attempt : HTTPS, and public addresses only. Allow `http://` or a private
network only for a receiver you run yourself on the network of the instance.
The calls go out directly, without the proxy of the environment.

The secrets are stored encrypted under a key derived from `SECRET_KEY`. Rotate
`SECRET_KEY` with `SECRET_KEY_FALLBACKS` holding the previous key, and the
webhooks keep signing; a database restored on an instance with another key
fails its deliveries until each secret is replaced.

## Enterprise Managed Auth

```bash
MCP_EMA_ISSUER=https://idp.example.com/oauth2/default   # empty : off
MCP_EMA_ACCESS_TOKEN_LIFETIME_HOURS=8
```

Lets the identity provider of the organization sign people in to the MCP
server without a consent page : it issues an identity assertion for a person,
and the token endpoint exchanges it for an access token acting as the account
with the same email ([reference](../reference/mcp-server.md#enterprise-managed-auth)).
Off by default. Set `MCP_EMA_ISSUER` to the one issuer you trust, exactly as it
appears in the assertions' `iss` (path and trailing slash included, https only),
and register the client the identity provider names in its assertions as an
OAuth application of the instance beforehand : the exchange requires its secret.

Once set, the server fetches the issuer's OpenID configuration and its signing
keys (`jwks_uri`) : **traffic leaving the instance**, to that issuer only, when
an assertion arrives, then cached. `MCP_EMA_ACCESS_TOKEN_LIFETIME_HOURS` bounds
how long a person removed from the identity provider keeps access.

## Single sign-on

People sign in with the account of their organization, checked by its identity
provider, through OpenID Connect or SAML 2.0 (rules :
[specification §8.3](../specs/m0-accounts/README.md#83-single-sign-on-sso)).
Off by default : the sign-in page shows a button per provider named here and
none otherwise, and every address under `/accounts/sso/` answers *not found*.

**OpenID Connect** (Entra ID, Google Workspace, Keycloak, Okta) :

```bash
SSO_OIDC_ISSUER=https://login.example.com/realms/acme   # exactly the iss of the ID tokens; empty : off
SSO_OIDC_CLIENT_ID=cairn
SSO_OIDC_CLIENT_SECRET=...            # empty for a public client (PKCE only)
SSO_OIDC_SCOPES=openid email profile  # add the scope that releases the groups, when the provider needs one
SSO_OIDC_GROUPS_CLAIM=groups          # the claim that lists the person's groups
SSO_OIDC_NAME=Acme ID                 # the button reads "Sign in with Acme ID"
```

Register a confidential client (authorization code, PKCE) whose redirect address
is `https://<host>/accounts/sso/oidc/callback/`. The server reads the issuer's
OpenID configuration and keys, exchanges the code of each sign-in at its token
endpoint and, when the ID token carries no email, reads its user information
endpoint : **traffic leaving the instance**, to the issuer only, over HTTPS
(configuration and keys cached five minutes). The browser goes to the issuer's
authorization endpoint, a navigation the Content Security Policy does not
govern.

**SAML 2.0** (ADFS, Entra ID, Okta, Keycloak) :

```bash
SSO_SAML_IDP_ENTITY_ID=https://sts.acme.example/adfs/services/trust   # empty : off
SSO_SAML_IDP_SSO_URL=https://sts.acme.example/adfs/ls/                # HTTP-Redirect binding
SSO_SAML_IDP_CERTIFICATE=MIIC...      # PEM, or the base64 body of the metadata; comma-separated during a rollover
SSO_SAML_SP_ENTITY_ID=                # empty : the address of the metadata below
SSO_SAML_EMAIL_ATTRIBUTE=             # empty : email, mail, the Microsoft claim type, then the NameID
SSO_SAML_GROUPS_ATTRIBUTE=            # empty : groups, memberOf, the Microsoft and ADFS group claim types
SSO_SAML_NAME=Acme ADFS
```

Give the identity provider the metadata at
`https://<host>/accounts/sso/saml/metadata/` (entity ID, assertion consumer
service `https://<host>/accounts/sso/saml/acs/`, HTTP-POST). It must sign the
response or the assertion with SHA-256 or stronger, and not encrypt the
assertion; the name identifier must be persistent or the email, never
transient. The server calls nobody : the browser carries both messages. SAML
needs HTTPS : the answer is a cross-site POST, which only a `Secure` cookie
follows.

**Both** :

```bash
SITE_URL=https://grc.example.com   # the addresses above are built on it when set, else on the request's host
SSO_CREATE_USERS=False             # a first sign-in creates the account
SSO_LINK_EXISTING_USERS=False      # a first sign-in takes over the account with the same email
```

A person is found by the identity the provider asserts (issuer and subject),
not by their email : their first sign-in writes it on their account. With both
settings off, that first sign-in finds no account, so choose at least one.
`SSO_LINK_EXISTING_USERS` lets the first sign-in take over the account that has
the same email and no identity yet (the accounts an administrator created) :
turn it on only for a provider that controls the emails it asserts, since a
multi-tenant provider where anyone sets their own address would hand out other
people's accounts. `SSO_CREATE_USERS` gives an account to everyone the provider
vouches for : restrict who may use the application on the provider's side.

The groups follow the provider where an administrator says so : list the values
of the provider's groups on a group of Cairn (*Identity provider groups*), and
at each sign-in the person joins it when they have one of them, and leaves it
otherwise. `GET /api/v1/sso/` and the MCP tool `get_single_sign_on` show what
is configured and the addresses to register, never the secret.

## Lifecycle definitions across workers

```bash
LIFECYCLE_CACHE_TTL=5   # seconds a worker trusts its in-memory lifecycle definitions
```

The lifecycles edited under *Administration > Lifecycles* are cached in each
worker process. A worker checks the table again at most every
`LIFECYCLE_CACHE_TTL` seconds, so an edit saved by one worker is applied by the
others within that delay. Lower it for a faster propagation at the cost of one
small query more often; there is rarely a reason to raise it.

## Superuser bootstrap

`DJANGO_SUPERUSER_EMAIL` and `DJANGO_SUPERUSER_PASSWORD` are read by the
container entrypoint, not by the settings, and create an administrator on first
startup. They are an alternative to the
[first-run onboarding screen](../specs/m0-accounts/onboarding.md), which is the
better path for a human operator because it also configures the company.
