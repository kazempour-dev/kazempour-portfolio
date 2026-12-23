# Portfolio Django — présentation à Genève

**En ligne :** <https://kazempour.dev>

Ce dépôt contient un portfolio personnel en français, conçu pour une démonstration à l’École d’informatique de Genève. Les données affichées sont volontairement vides : renseignez uniquement vos propres informations dans l’administration.

## Démarrage local (Windows / PowerShell)

Prérequis : Python 3.15 (ou une version prise en charge par Django 6).

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Sous Linux, seule la création de l’environnement change (un `.venv` créé sous Windows n’y fonctionne pas) :

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Ouvrez `http://127.0.0.1:8000/` et connectez-vous à `http://127.0.0.1:8000/admin/`. La commande `createsuperuser` demande le mot de passe de manière interactive ; ne le mettez jamais dans un fichier ni dans Git.

Dans l’administration, créez un Profil, des Compétences, des Contacts et des Projets. Un projet ne devient public qu’avec le statut **Publié**. Cochez **Afficher à l’accueil** seulement pour un projet déjà publié. Le bouton « View on site » d’un brouillon ouvre son aperçu protégé pour les administrateurs.

## Personnalisation et vérification

- Couleurs, polices et espacements : variables CSS en haut de `static/css/site.css`.
- Exécuter les vérifications : `python manage.py check` puis `python manage.py test`.
- Créer les migrations après modification des modèles : `python manage.py makemigrations` puis `python manage.py migrate`.
- Sauvegarder le contenu : `python manage.py dumpdata portfolio --indent 2 > backup-content.json`.
- Sauvegarder les images : copiez le dossier `media/` vers un emplacement chiffré et sûr. Pour restaurer le contenu : `python manage.py loaddata backup-content.json`.

`db.sqlite3`, `media/`, `.env` et `.venv/` sont exclus de Git. `requirements.txt` fixe les plages de dépendances, tandis que `.env.example` documente la configuration de production sans contenir de secret.

## Préparation Ubuntu / Hetzner

Quand le serveur, le domaine et la méthode d’accès seront connus, appliquez les étapes à la version réelle d’Ubuntu :

1. Installez Python, PostgreSQL, Nginx et un certificat via Certbot ; créez un utilisateur PostgreSQL dédié.
2. Clonez le dépôt dans un dossier applicatif, créez `.venv`, installez `requirements.txt`, puis renseignez un fichier d’environnement protégé à partir de `.env.example` avec `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS`, et les variables `POSTGRES_*`. `DJANGO_SECRET_KEY` est obligatoire : avec `DJANGO_DEBUG=0`, l’application refuse de démarrer sans une vraie clé.
3. Exécutez `migrate` et `collectstatic`; servez Django avec Gunicorn derrière un service systemd activé au démarrage.
4. Configurez Nginx pour le domaine, les fichiers statiques et `MEDIA_ROOT` sur un volume persistant hors des déploiements; redirigez HTTP vers HTTPS.
5. Sauvegardez régulièrement PostgreSQL (`pg_dump`) et le répertoire persistant des médias vers un stockage distinct; testez une restauration.

Le critère final est la réponse HTTPS sur le domaine, le redémarrage réussi du service et la conservation de la base et des images après un déploiement.

## انتشار روی Hetzner (kazempour.dev)

نسخهٔ عملیاتی با Caddy، Gunicorn، PostgreSQL و کاربر سرویس `portfolio` اجرا می‌شود. تنظیمات محرمانه در `/etc/kazempour/kazempour.env`، رسانه‌ها در `/srv/kazempour/shared/media` و نسخه‌های استقرار در `/srv/kazempour/releases` هستند؛ هیچ‌کدام را در Git قرار ندهید.

برای ایجاد مدیر، با SSH به سرور وارد شوید و دستور زیر را اجرا کنید؛ رمز عبور فقط به‌صورت تعاملی در همان ترمینال وارد می‌شود:

```bash
sudo -u portfolio bash -c 'set -a; . /etc/kazempour/kazempour.env; set +a; cd /srv/kazempour/current; /srv/kazempour/venv/bin/python manage.py createsuperuser'
```

روند انتشار نسخهٔ بعدی: ابتدا در ویندوز `python manage.py test` را اجرا کنید؛ یک پوشهٔ انتشار تازه روی سرور بسازید، کد را در آن منتقل کنید، لینک `current` را بعد از موفقیت آزمون‌ها به نسخهٔ تازه تغییر دهید، سپس با محیط محرمانه `migrate --noinput`، `python tools/build_catalogs.py`، `collectstatic --noinput` و `check --deploy` را اجرا و در پایان `systemctl restart kazempour` کنید. پیش از migration از `pg_dump` و پوشهٔ رسانه نسخه بگیرید. بازگشت به نسخهٔ قبل با برگرداندن symlink `current` به پوشهٔ release قبلی و راه‌اندازی دوبارهٔ سرویس انجام می‌شود؛ migrationهای برگشت‌ناپذیر نیازمند بازیابی پایگاه‌داده‌اند.

بکاپ روزانه با `kazempour-backup.timer` در `/srv/kazempour/shared/backups` ذخیره می‌شود. بازیابی PostgreSQL از یک فایل `database-*.dump` با `pg_restore` و بازیابی رسانه با استخراج فایل `media-*.tar.gz` در `/srv/kazempour/shared` انجام می‌شود. این بکاپ‌ها روی همان سرورند؛ برای مقاومت در برابر از دست‌رفتن کل سرور، آن‌ها را به یک مقصد رمزنگاری‌شدهٔ خارج از Hetzner منتقل کنید.

## Répétition de la démo

1. Dans `/admin/`, créez un projet au statut **Brouillon**, ajoutez une décision technique et cliquez sur « View on site » : l’aperçu administrateur est visible.
2. Dans une fenêtre privée, ouvrez l’URL publique du brouillon : elle répond 404, ce qui illustre la séparation entre préparation et publication.
3. Cochez **Afficher à l’accueil**, puis cliquez sur **Publier**.
4. Actualisez la fenêtre privée : le projet est maintenant visible sur la liste et l’accueil. Changez son titre et rechargez l’ancienne URL pour montrer que l’identifiant stable préserve le lien.

## راهنمای چهارزبانه

زبان پیش‌فرض عمومی فرانسوی است و URLهای موجود مانند `/projects/` تغییر نکرده‌اند. نسخه‌های انگلیسی، فارسی و آلمانی به‌ترتیب زیر هستند: `/en/`، `/fa/` و `/de/`. انتخاب‌گر بالای سایت کاربر را روی همان صفحه یا همان پروژه نگه می‌دارد. صفحهٔ فارسی خودکار `lang="fa"` و `dir="rtl"` می‌گیرد و متن فرانسویِ fallback نیز با `lang="fr" dir="ltr"` مشخص می‌شود.

### ترجمهٔ محتوا

در [پنل مدیریت](http://127.0.0.1:8000/admin/) به **Projects** بروید، یک پروژه را باز کنید و متن‌ها را در بخش‌های **French content**، **English content**، **Persian content** و **German content** وارد کنید. عکس، لینک کد، لینک دمو، UUID، وضعیت انتشار و انتخاب برای صفحهٔ خانه مشترک‌اند. اگر زبان مقصد خالی باشد، متن فرانسوی همان فیلد نشان داده می‌شود. همین ساختار برای معرفی در **Profile**، مهارت‌ها در **Skills** و برچسب تماس در **Contacts** وجود دارد.

انتخاب‌گر زبان بالای پنل فقط در session مدیر ذخیره می‌شود و مستقل از cookie زبان سایت عمومی است؛ بنابراین می‌توانید پنل فارسی را هنگام ویرایش محتوای آلمانی نگه دارید.

### ترجمهٔ دکمه‌ها و افزودن زبان

- متن‌های ثابت و labelهای مدل‌ها با `gettext` در قالب‌ها، [models.py](./portfolio/models.py)، [admin.py](./portfolio/admin.py) و [views.py](./portfolio/views.py) علامت‌گذاری شده‌اند. catalogهای فعلی در [locale/](./locale) قرار دارند. برای تغییر ترجمهٔ یک دکمه، `msgid` متن آن را در فایل `locale/<language>/LC_MESSAGES/django.po` پیدا و `msgstr` را تغییر دهید، سپس فایل MO را کامپایل کنید.
- در این ویندوز GNU gettext نصب نیست؛ `makemessages` به `msguniq` و `compilemessages` به `msgfmt` نیاز دارد. GNU gettext نسخهٔ 0.19 یا جدیدتر را نصب کنید و پوشهٔ `bin` آن را به `PATH` اضافه کنید، سپس اجرا کنید: `python manage.py makemessages -l de` و `python manage.py compilemessages`.
- تا وقتی GNU gettext نصب نشده، برای catalogهای فعلی می‌توانید `python tools/build_catalogs.py` را اجرا کنید؛ این اسکریپت PO/MOهای موجود را با `polib` می‌سازد. برای افزودن زبان جدید، کد و نامش را به `LANGUAGES` در [settings.py](./config/settings.py)، کلیدهای مدل‌ها، mapهای [build_catalogs.py](./tools/build_catalogs.py) و تست‌ها بیفزایید؛ سپس پوشهٔ locale و URL prefix متناظر را تولید و تست کنید.

## کارهای روزمرهٔ سایت

### اولین عکس و ویدیو

1. در پنل به **Media library → Add Media** بروید. برای عکس، **Media type = Image** و برای ویدیو، **Video** را انتخاب کنید. عکس فقط JPG/JPEG/PNG/WebP تا 8MB و ویدیو فقط MP4/WebM تا 80MB است. برای ویدیو می‌توانید **Video poster** هم وارد کنید.
2. متن جایگزین و توضیح را در چهار بخش زبانی همان فرم وارد کنید، سپس ذخیره کنید. یک رسانه می‌تواند در چند بخش استفاده شود. ستون Usage محل استفاده را نمایش می‌دهد و تا زمانی که استفاده می‌شود حذف آن را نمی‌پذیرد.
3. به **Content blocks → Add Content block** بروید؛ در Placement، پروژه را انتخاب کنید، نوع را Image یا Video بگذارید و رسانه را انتخاب کنید. در همین صفحه دکمه‌های ↑ و ↓ ترتیب را تغییر می‌دهند. فیلدهای فرم بر اساس نوع انتخاب‌شده نمایش داده می‌شوند.
4. یک بخش تازه ابتدا منتشر نشده است. آن را پس از بازبینی، با تیک **Published** منتشر کنید. برای دیدن پیش‌نویس پروژه، پروژه را در **Projects** باز کنید و از «View on site» استفاده کنید؛ این مسیر فقط برای مدیران باز است.

### مدیریت صفحه و ظاهر

- برای خانه یا درباره، در **Content blocks → Add Content block** به‌جای پروژه، Page را انتخاب کنید. نوع‌های پشتیبانی‌شده Text، Image، Gallery، Video، Link button و Featured projects هستند. بخش‌های خالی یا Visible=خاموش روی سایت عمومی نمایش داده نمی‌شوند.
- در **Site settings** عنوان سایت، متن پایین صفحه، رنگ تأکیدی محدود و ترتیب منو را تغییر دهید. برای حفظ ظاهر یکدست فقط رنگ‌های ارائه‌شده را انتخاب کنید.
- در **Projects** ستون‌های وضعیت انتشار، منتخب‌بودن، آخرین ویرایش، کامل‌بودن ترجمه و وجود نسخهٔ پیش‌نویس را ببینید. در فرم پروژه، **ذخیرهٔ پیش‌نویس خصوصی** تغییر را فقط برای شما نگه می‌دارد، **ذخیره و پیش‌نمایش** آن را خصوصی نشان می‌دهد، **انتشار** عمومی‌اش می‌کند و **برداشتن از سایت** آن را دوباره پنهان می‌کند.
- در **راه‌های تماس** نوع تماس را انتخاب کنید و ایمیل، شماره، لینک یا نام کاربری را بنویسید. بلافاصله در صفحهٔ تماس دیده می‌شود و با خاموش کردن نمایش، بدون حذف پنهان می‌شود.
- در متن بخش‌ها، بین پاراگراف‌ها یک خط خالی بگذارید و برای تیتر، خط را با `## ` شروع کنید.

## کارهای روزمره (از همین کامپیوتر)

| کار | دستور |
|---|---|
| انتشار نسخهٔ جدید | `git add -A && git commit -m "توضیح"` و بعد `tools/deploy.sh` |
| برگرداندن نسخهٔ قبلی | `tools/rollback.sh` |
| گرفتن پشتیبان‌ها از سرور | `tools/pull-backups.sh` (خودکار هر روز؛ در `~/kazempour-backups`) |
| بررسی آنلاین بودن سایت | `tools/check-site.sh` (خودکار هر ۱۵ دقیقه؛ اگر سایت قطع شود پیام روی دسکتاپ می‌آید) |

- `deploy.sh` اول آزمون‌ها را اجرا و از سرور پشتیبان می‌گیرد، نسخه را در پوشهٔ جدا آزمایش می‌کند و فقط اگر همه‌چیز سالم بود سایت را روی آن می‌برد؛ در غیر این صورت نسخهٔ قبلی می‌ماند.
- زمان‌بندها: `systemctl --user list-timers 'kazempour-*'`.
- آمار بازدید در صفحهٔ اول پنل مدیریت است. فقط مجموع روزانهٔ هر صفحه ذخیره می‌شود؛ آدرس IP و کوکی ذخیره نمی‌شود و بازدید خود شما وقتی وارد پنل هستید شمرده نمی‌شود.
- تصویر اشتراک‌گذاری (`static/img/og-card.jpg`) از عکس فعلی ساخته شده است؛ اگر عکس را عوض کردید، این تصویر هم باید دوباره ساخته شود.
- نقشهٔ کرهٔ زمین با `tools/make_earth_texture.py` از داده‌های آزاد Natural Earth ساخته می‌شود.
