# to get to folder in terminal: cd ~/Documents/pythonProject/campi\ flegrei

from os import environ

SESSION_CONFIGS = [
    dict(
        name='guess_two_thirds',
        app_sequence=['guess_two_thirds'],
        num_demo_participants=3,
        rounds=3,
    ),
    #dict(
    #    name='wtp_survey', app_sequence=['wtp_survey'], num_demo_participants=2
    #),
    #dict(
    #    name='pgg',        # must match app folder
    #    display_name="pgg",
    #    num_demo_participants=4,
    #    app_sequence=['pgg'],
    #),
    dict(
        name='double_auction',
        display_name='Pit Market',
        app_sequence=['double_auction'],
        num_demo_participants=4,
        # ── Customize supply / demand here ──────────────────────────────────
        # Half the players become buyers, the rest become sellers.
        # The lists below are shuffled and re-assigned each round.
        # Make both lists the same length as your intended buyer/seller count.
        buyer_values=[10, 9, 8, 7, 6, 5, 4, 3, 2, 1],
        seller_costs=[1,  2, 3, 4, 5, 6, 7, 8, 9, 10],
        #num_bots=18,
        # ────────────────────────────────────────────────────────────────────
    ),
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
        name='prisoners_dilemma',
        display_name='Prisoner\'s Dilemma (Fixed Partner)',
        app_sequence=['prisoners_dilemma'],
        num_demo_participants=4,
        # Payoffs are defined directly in prisoners_dilemma/__init__.py.
        # Edit PAYOFF_LOW and PAYOFF_HIGH there to change the stakes.
    ),
    dict(
        name='prisoners_dilemma_random',
        display_name='Prisoner\'s Dilemma (Random Matching)',
        app_sequence=['prisoners_dilemma'],
        num_demo_participants=4,
        # To activate random matching, open prisoners_dilemma/__init__.py,
        # comment out the fixed-matching block in creating_session(), and
        # uncomment the subsession.group_randomly() line below it.
    ),
    dict(
        name='ultimatum_fixed',
        display_name='Experiment 4 — Ultimatum Game, Fixed Partner',
        app_sequence=['ultimatum'],
        num_demo_participants=4,
        # Matching: FIXED — see creating_session() in ultimatum/__init__.py
    ),
    dict(
        name='ultimatum_random',
        display_name='Experiment 4 — Ultimatum Game, Random Matching',
        app_sequence=['ultimatum'],
        num_demo_participants=4,
        # To activate random matching, open ultimatum/__init__.py,
        # comment out the fixed-matching block and uncomment group_randomly().
    ),
    dict(
        name='crsd',
        display_name='Collective-Risk Social Dilemma',
        app_sequence=['crsd'],
        num_demo_participants=4,
        # To activate random matching, open ultimatum/__init__.py,
        # comment out the fixed-matching block and uncomment group_randomly().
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
