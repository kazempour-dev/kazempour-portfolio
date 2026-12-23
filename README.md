# kazempour.dev

![Django 6](https://img.shields.io/badge/Django-6.0-0C4B33)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1)
![Languages](https://img.shields.io/badge/languages-FR%20·%20EN%20·%20DE%20·%20FA-F0B400)
![Tests](https://img.shields.io/badge/tests-46-2EA44F)

My personal portfolio: who I am, the story of how I came to computers, and
case studies of what I build. It runs on my own server.

**Live:** <https://kazempour.dev> · Case study:
[Afghan Volleyball Genève](https://kazempour.dev/en/projects/b9987f32-ec99-4790-b6ec-df110118603f/)
([code](https://github.com/kazempour-dev/avg-volley))

![Home page on a computer and, in Persian, on a phone](docs/screenshots/hero.webp)

## What it does

- **Four languages, one address per page.** French, English, German and
  Persian (right to left). The language menu keeps you on the same page or
  project. Missing translations fall back to French and are marked as French.
- **Case studies, not just cards.** Each project tells the problem, the
  approach, a technical decision and the outcome, followed by images, galleries,
  videos and buttons that the owner arranges in the admin.
- **Draft, preview, publish.** Changes can be saved privately and previewed
  before they go public. A draft answers 404 to visitors, and each project keeps
  a stable link even when its title changes.
- **An admin that guides the owner.** A task-based home page, a built-in site
  guide, and a project list that shows which translations are still missing.
- **Found by search engines, shared nicely.** Sitemap, robots.txt, link
  previews, a web manifest and schema.org data about the owner.
- **Visits without tracking.** Only daily totals per page are stored: no IP
  address, no cookie, and the owner's own visits are not counted.
- **A story you scroll through.** An animated timeline, a galaxy and a globe.
  Without JavaScript the page is complete and still, and motion is skipped for
  visitors who prefer reduced motion.

## Screenshots

![The About page in German: a scrolling timeline](docs/screenshots/story.webp)

![A case study: technical decision, outcome, and links to the code and the live site](docs/screenshots/case-study.webp)

## How it is built

| Layer | Choice |
|---|---|
| Application | Python, Django 6, Django admin reorganised around tasks |
| Data | PostgreSQL in production, SQLite for local work |
| Front end | Server-rendered HTML and CSS, two small scripts, no framework |
| Security | Content-Security-Policy with scripts from the site only, HTTPS, secrets kept outside Git |
| Server | Ubuntu, Caddy, Gunicorn, systemd |
| Operations | One-command deployment with tests, a backup and automatic rollback; daily backups; uptime check |

`tools/deploy.sh` runs the tests on this computer, backs up the server, tests
the new release again on the server, switches to it and checks the public
pages. If anything fails, the previous release stays live.

## Run it locally

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open <http://127.0.0.1:8000/>; the admin is at <http://127.0.0.1:8000/admin/>.
Run the tests with `python manage.py test portfolio`.

Production settings are listed in [.env.example](.env.example). The owner's
guide, covering content, translations, deployment and backups, is in
[docs/GUIDE.md](docs/GUIDE.md) (French and Persian).

## License

The code is released under the [MIT License](LICENSE).

The license does not cover my personal material: my name and logo
(`kazempour-logo.png` and the icons made from it), the photo and texts on the
live site, and `static/img/og-card.jpg`. The fonts in `static/fonts/` keep their
own licenses (SIL Open Font License). The database and uploaded media are not
part of this repository.
