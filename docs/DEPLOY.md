# Public deployment on an Oracle Cloud Always Free VM

This guide puts Raziel Relay LLM online 24/7 at no cost, so anyone can use the
web UI from a browser:

- an Oracle Cloud **Always Free** VM (`VM.Standard.E2.1.Micro`, 1 GB RAM) runs
  the FastAPI server as a systemd service;
- **Caddy** serves it over HTTPS with an automatic Let's Encrypt certificate;
- a free host name from **sslip.io** (or DuckDNS) points to the VM's IP;
- the LLM work goes to free provider tiers (Groq, Gemini, OpenRouter).

The server uses about 120 MB of RAM. Every tenancy may run two
`VM.Standard.E2.1.Micro` instances, so a second VM keeps Raziel separate from
anything else you run.

## 1. Create the VM

In the Oracle Cloud console, open **Compute > Instances > Create instance**:

1. Image: **Canonical Ubuntu 24.04**.
2. Shape: **VM.Standard.E2.1.Micro** (marked "Always Free-eligible").
3. Networking: your existing VCN and public subnet, with a public IPv4
   address. Reserve the address (Networking > Reserved public IPs) so it does
   not change when the VM restarts.
4. SSH keys: upload your public key.

Then open the ports in the subnet's **security list** (Networking > Virtual
cloud networks > your VCN > Security lists > Add ingress rules):

| Source CIDR | Protocol | Destination port |
|---|---|---|
| 0.0.0.0/0 | TCP | 80 |
| 0.0.0.0/0 | TCP | 443 |

## 2. Prepare the system

Connect with `ssh ubuntu@<PUBLIC_IP>` and run:

```bash
# Oracle's Ubuntu images block everything except SSH in iptables.
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT
sudo netfilter-persistent save

# 1 GB of swap makes pip installs reliable on 1 GB of RAM.
sudo fallocate -l 1G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab

sudo apt update && sudo apt install -y git python3-venv
```

## 3. Install Raziel

```bash
sudo git clone https://github.com/waltermoinac-cmyk/raziel_relay_llm.git /opt/raziel_relay_llm
sudo useradd --system --home-dir /opt/raziel_relay_llm --shell /usr/sbin/nologin raziel
cd /opt/raziel_relay_llm
sudo python3 -m venv venv
sudo venv/bin/pip install --no-cache-dir -r requirements-server.txt
sudo install -d -m 0700 -o raziel -g raziel keys data
sudo install -m 0600 -o raziel -g raziel .env.example .env
sudo nano .env
```

Settings for a public server (keep the rest of `.env.example` as it is):

```env
GROQ_API_KEY=<your Groq key>
GEMINI_API_KEY=<your Gemini key>

# Two free providers, each stage with the other as fallback.
# Gemini stages use gemini-3.5-flash-lite (the Flash-Lite model has a much
# larger free daily quota than Flash).
CONTEXT_PROVIDER=gemini
CONTEXT_FALLBACK_PROVIDER=groq
RESPONSE_PROVIDER=groq
RESPONSE_FALLBACK_PROVIDER=gemini
REVIEW_PROVIDER=gemini
REVIEW_FALLBACK_PROVIDER=groq
REVIEW_FALLBACK_MODEL=openai/gpt-oss-20b

RAZIEL_PUBLIC_MODE=true
RAZIEL_TRUSTED_PROXY_HOPS=1
RAZIEL_PUBLIC_PER_MINUTE=5
RAZIEL_PUBLIC_PER_DAY=50
RAZIEL_PUBLIC_GLOBAL_PER_DAY=100
# Anonymous log of questions and answers, kept 30 days (see below).
RAZIEL_SAVE_ANSWERS=true
RAZIEL_ANSWERS_RETENTION_DAYS=30
RAZIEL_PRIVACY_NOTICE=Las preguntas y respuestas se guardan de forma anónima durante {days} días para mejorar el servicio. No escribas datos personales.
# Your own key, to use the server without the public limits.
RAZIEL_API_KEYS=<output of: python3 -c "import secrets; print(secrets.token_urlsafe(32))">
```

Set `RAZIEL_PUBLIC_GLOBAL_PER_DAY` from your provider quotas: a query makes
up to three provider calls (context, response, review). In December 2026 the
free quotas were roughly 100 requests a day per Groq model and about 500 a day
for Gemini Flash-Lite (per Google Cloud project, reset at midnight Pacific
time), which is why the default is 100 queries a day. Check your current numbers on each provider's limits page
(for Groq, Settings > Limits in the console).

Keep one value per line. Do not put comments after a value on the same line.

## 4. Run it as a service

```bash
sudo cp deploy/raziel-relay.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now raziel-relay
systemctl status raziel-relay --no-pager
curl -s http://127.0.0.1:8000/health
```

The server listens on 127.0.0.1 only; Caddy is the public entry point.

## 5. HTTPS with Caddy

Install Caddy from its official repository
(see https://caddyserver.com/docs/install):

```bash
sudo apt install -y debian-keyring debian-archive-keyring apt-transport-https curl
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | sudo gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' | sudo tee /etc/apt/sources.list.d/caddy-stable.list
sudo chmod o+r /usr/share/keyrings/caddy-stable-archive-keyring.gpg
sudo chmod o+r /etc/apt/sources.list.d/caddy-stable.list
sudo apt update && sudo apt install -y caddy
```

Pick the host name. With sslip.io no sign-up is needed: write the IP with
dashes, for example `203-0-113-10.sslip.io` for `203.0.113.10`. For a nicer
name, create a free DuckDNS subdomain that points to the same IP.

```bash
sudo cp deploy/Caddyfile /etc/caddy/Caddyfile
sudo sed -i 's/raziel.example.invalid/<YOUR-HOST-NAME>/' /etc/caddy/Caddyfile
sudo systemctl reload caddy
curl -s https://<YOUR-HOST-NAME>/health
```

Open `https://<YOUR-HOST-NAME>/` in a browser. That is the address to share.

## 6. Updates and logs

```bash
cd /opt/raziel_relay_llm
sudo git pull
sudo venv/bin/pip install --no-cache-dir -r requirements-server.txt
sudo systemctl restart raziel-relay
journalctl -u raziel-relay -n 100 --no-pager
```

In public mode the service log records the length of each question, not its
text.

## Reviewing questions and answers

With `RAZIEL_SAVE_ANSWERS=true`, each answer is stored in
`data/answers.db` (SQLite) with the hour it was asked (UTC), tier, question,
answer, the models that answered, response time and status. No IP address,
partial address, user agent or other identifier is stored, and rows older
than `RAZIEL_ANSWERS_RETENTION_DAYS` are deleted automatically. The web UI
shows the `RAZIEL_PRIVACY_NOTICE` text under the question box while the log is
on. Visitors can also save any answer themselves as Markdown or PDF.

Export the log as CSV:

```bash
cd /opt/raziel_relay_llm
sudo -u raziel venv/bin/python -m scripts.export_answers > ~/answers.csv
sudo -u raziel venv/bin/python -m scripts.export_answers --limit 20
```

About 3 KB per answer, so 100 answers a day for 30 days is roughly 9 MB.
Visitors may still type personal data into a question, so read the export
with that in mind and do not publish it.

## Optional: a local model as the last fallback

A local model removes the dependence on free-account terms, but a 1 GB VM
cannot run one usefully: `VM.Standard.E2.1.Micro` has a baseline of 1/8 OCPU
and Azure B1s is burstable, so even a 0.5B model would be very slow. The
Always Free Ampere A1 allowance (2 OCPUs and 12 GB in total, when the region
has capacity) can run a 3B model at a few tokens per second, so a full answer
takes a minute or more and the VM serves about one question at a time. Use it
as the last link of the chain, not as the main provider.

On the A1 VM, install Ollama, pull a small model (for example
`ollama pull qwen2.5:3b`), make it listen on the VCN's private address
(`OLLAMA_HOST=0.0.0.0` in the service) and allow port 11434 only from the
Raziel VM's private IP in the security list. Then, on the Raziel VM:

```env
OLLAMA_BASE_URL=http://<A1_PRIVATE_IP>:11434/v1
OLLAMA_TIMEOUT=300
RESPONSE_FALLBACK_PROVIDER=gemini,ollama
RESPONSE_FALLBACK_MODEL=,qwen2.5:3b
```

Ollama calls get a 300-second timeout and no retries by default.

## Limits and caveats

- **Free quotas are shared by every visitor.** When the server-wide or
  per-address budget is used up, visitors get HTTP 429 with a `Retry-After`
  time and the UI tells them when to try again. When the provider itself
  rejects a call, the answer says it could not be generated.
- **Idle reclamation.** Oracle may stop an Always Free VM whose CPU (95th
  percentile) and network use both stay under 20% for 7 days. Steady real
  traffic avoids it; if the VM is stopped, start it again from the console.
- **In-memory limits.** Budgets are kept per process and reset on restart.
  They are not DoS protection; for heavy abuse, put the site behind a CDN such
  as Cloudflare's free plan and set `RAZIEL_TRUSTED_PROXY_HOPS=2`.
- **Signing keys** live in `keys/` and stay across restarts. Never commit them.
