# to get to folder in terminal: cd ~/Documents/pythonProject/campi\ flegrei

from os import environ

SESSION_CONFIGS = [
    dict(
        name='pit_market',
        display_name='Experiment 6 — Pit Market (decentralized, chat + offers)',
        app_sequence=['pit_market'],
        num_demo_participants=6,
        # Cards come from the class-size rule in pit_market/cards.py (base deck at 18
        # students, competitive price $6). Print the table: python pit_market/cards.py
        # To force a deck, add buyer_values=[...] and seller_costs=[...] whose lengths
        # match the class. Odd classes: odd_extra_role='buyer' (default) or 'seller'.
        tax_round=7, tax_amount=1,         # $1 tax on sellers in period 7
        ceiling_round=8, ceiling_price=6,  # $6 price ceiling in period 8
    ),
    dict(
        name='crsd',
        display_name='Experiment 7 — Collective-Risk Social Dilemma (card game)',
        app_sequence=['crsd'],
        num_demo_participants=6,
        # Whole class in one group. Threshold = number of students. Rounds 1-4 no risk,
        # 5-8 20% risk, 9-12 80% risk. Instructor pauses: see the notes in crsd/__init__.py.
    ),
]

# ---- Rooms (single public link + unique seats) ----
ROOMS = [
    dict(
        name='ECO_212',
        display_name='ECO 212 Lobby',
        participant_label_file='_rooms/eco212_labels.txt',
        # Optional: uncomment if you want to tag sessions created from this room
        # use_secure_urls=False,
    ),
]


# if you set a property in SESSION_CONFIG_DEFAULTS, it will be inherited by all configs
# in SESSION_CONFIGS, except those that explicitly override it.
# the session config can be accessed from methods in your apps as self.session.config,
# e.g. self.session.config['participation_fee']

SESSION_CONFIG_DEFAULTS = dict(
    real_world_currency_per_point=1.00, participation_fee=0.00, doc=""
)

PARTICIPANT_FIELDS = ['full_name']
SESSION_FIELDS = []

# ISO-639 code
# for example: de, fr, ja, ko, zh-hans
LANGUAGE_CODE = 'en'

# e.g. EUR, GBP, CNY, JPY
REAL_WORLD_CURRENCY_CODE = 'EUR'
USE_POINTS = True
POINTS_CUSTOM_NAME = 'points'

ADMIN_USERNAME = 'admin'
# for security, best to set admin password in an environment variable
ADMIN_PASSWORD = environ.get('OTREE_ADMIN_PASSWORD')

DEMO_PAGE_INTRO_HTML = """ """

SECRET_KEY = '2674679315957'
