import math
import random
import statistics
import time

from otree.api import *

doc = """
Pit market (Experiment 6), decentralized version.

Mirrors the classroom pit market: each student is a buyer or a seller and gets
one private card per period. Students appear as dots in a shared "room".
Nobody's price is shown on the floor: as in the room, a student has to go and
ask. Clicking a dot opens a private one-to-one chat (cards are never shown).
Buyers and sellers ask each other for prices and send each other price offers;
the receiver of an offer can accept or decline it. As in the room, a student
negotiates with one trader at a time: the first chat or offer between two free
traders starts a conversation, both are "busy" until one of them ends it, they
trade, or the period ends. An accepted offer goes to
the "front desk": if the price is below the seller's cost, above the buyer's
value, or above a price ceiling, the trade is invalidated and both keep
negotiating, as in the paper version. Valid trades are written on a public
whiteboard and both traders leave the market for the rest of the period.

Cards come from a fixed set for the class size (see cards.py). Every chat
message, offer, decline, withdrawal, invalidation, trade, and the start and end
of every conversation is stored with a timestamp (download it from the Data tab: "pit_market" custom
export).
"""

# ── Cards ────────────────────────────────────────────────────────────────────
# Sellers hold black cards (costs), buyers hold red cards (values). The card set
# depends on the class size; the rule and a printable table are in cards.py.
from .cards import cards_for_class_size, equilibrium, max_surplus

# Policy rounds (same as the analog session). Override in the session config.
DEFAULT_TAX_ROUND = 7       # round with a per-unit tax paid by sellers
DEFAULT_TAX_AMOUNT = 1
DEFAULT_CEILING_ROUND = 8   # round with a legal maximum price
DEFAULT_CEILING_PRICE = 6

MAX_CHAT_LENGTH = 200
FLOOR_W, FLOOR_H = 600, 400   # trading floor size, in the units used for positions and distances
MAX_PRICE = 100


class C(BaseConstants):
    NAME_IN_URL = 'pit_market'
    PLAYERS_PER_GROUP = None
    NUM_ROUNDS = 8
    TRADING_SECONDS = 300


# ── Models ────────────────────────────────────────────────────────────────────
class Subsession(BaseSubsession):
    pass


class Group(BaseGroup):
    start_time = models.FloatField()
    # Market results for the period (filled in live and when the period ends)
    policy = models.StringField()
    num_trades = models.IntegerField(initial=0)
    mean_price = models.FloatField()
    sd_price = models.FloatField()
    min_price = models.FloatField()
    max_price = models.FloatField()
    total_surplus = models.FloatField(initial=0)
    max_surplus = models.FloatField()
    efficiency = models.FloatField()
    num_chats = models.IntegerField(initial=0)
    num_offers = models.IntegerField(initial=0)
    num_invalid = models.IntegerField(initial=0)
    num_conversations = models.IntegerField(initial=0)
    # The session's card set (the same every period) and its competitive equilibrium
    deck_buyer_values = models.StringField(doc='all buyer values in play, as a list')
    deck_seller_costs = models.StringField(doc='all seller costs in play, as a list')
    eq_price_low = models.FloatField()
    eq_price_high = models.FloatField()
    eq_quantity_low = models.IntegerField()
    eq_quantity_high = models.IntegerField()


def likert(label):
    return models.IntegerField(
        label=label,
        choices=[
            [1, '1 — strongly disagree'],
            [2, '2 — disagree'],
            [3, '3 — agree'],
            [4, '4 — strongly agree'],
        ],
        widget=widgets.RadioSelectHorizontal,
    )


class Player(BasePlayer):
    name_entry = models.StringField(label='Please enter your first name (other traders will see it):')
    market_role = models.StringField()          # 'buyer' or 'seller'
    card = models.IntegerField()                # buyer value or seller cost
    traded = models.BooleanField(initial=False)
    trade_price = models.FloatField(blank=True)
    partner_id = models.IntegerField(blank=True)
    tax_paid = models.FloatField(initial=0)
    period_earnings = models.FloatField(initial=0)
    busy_with = models.IntegerField(initial=0, doc='id_in_group of the current conversation partner (0 = free)')

    # Bargaining measures for the period (one value per student per period)
    trade_time = models.FloatField(doc='seconds into the period when the trade was verified')
    trade_order = models.IntegerField(doc='position of this trade on the whiteboard')
    trade_offer_mine = models.BooleanField(doc='True if the accepted offer was this student\'s own')
    pos_x = models.FloatField(doc='position on the trading floor (0-600, left to right); a fixed seat for the whole session')
    pos_y = models.FloatField(doc='position on the trading floor (0-400, top to bottom)')
    nearest_other_side_dist = models.FloatField(doc='distance to the closest trader on the other side of the market')
    traders_opened = models.IntegerField(initial=0, doc='different traders whose conversation this student opened (any side)')
    first_open_time = models.FloatField(doc='seconds until this student first opened a conversation with the other side')
    first_open_dist = models.FloatField(doc='distance to the first trader on the other side whose conversation this student opened')
    first_open_rank = models.IntegerField(doc='1 = that trader was the closest one on the other side, 2 = second closest, ...')
    first_contact_time = models.FloatField(doc='seconds until this student first sent a chat or offer')
    first_contact_dist = models.FloatField(doc='distance to the first trader this student sent a chat or offer to')
    first_contact_rank = models.IntegerField(doc='closeness rank of that trader among the other side (1 = closest)')
    mean_contact_dist = models.FloatField(doc='mean distance to the traders this student sent a chat or offer to')
    partner_dist = models.FloatField(doc='distance to the trading partner')
    partner_rank = models.IntegerField(doc='closeness rank of the trading partner among the other side (1 = closest)')
    partners_contacted = models.IntegerField(initial=0, doc='traders this student sent a chat or offer to')
    conversations = models.IntegerField(initial=0, doc='traders this student exchanged any chat or offer with')
    chats_sent = models.IntegerField(initial=0)
    chats_received = models.IntegerField(initial=0)
    offers_sent = models.IntegerField(initial=0)
    offers_received = models.IntegerField(initial=0)
    offers_declined_by_me = models.IntegerField(initial=0)
    my_offers_declined = models.IntegerField(initial=0)
    offers_withdrawn = models.IntegerField(initial=0)
    invalid_trades = models.IntegerField(initial=0, doc='accepted trades this student was in that the front desk invalidated')
    first_offer_price = models.FloatField()
    first_offer_time = models.FloatField()
    first_offer_margin = models.FloatField(doc='surplus the opening offer claimed: price - cost (seller) or value - price (buyer)')
    conversations_started = models.IntegerField(initial=0, doc='conversations this student started (sent the first chat or offer)')
    conversations_had = models.IntegerField(initial=0, doc='conversations this student was in, started by either side')
    conversations_ended_by_me = models.IntegerField(initial=0, doc='conversations this student left with End conversation')
    mean_conversation_seconds = models.FloatField(doc='mean length of this student\'s finished conversations')

    survey_a = likert('a. I enjoyed this activity.')
    survey_b = likert('b. This experiment contributed to my learning of the subject matter.')
    survey_c = likert('c. I interacted with other students during this activity.')
    survey_d = likert('d. I stayed focused on the activity for most of the class.')


class Msg(ExtraModel):
    """One event in a private buyer–seller conversation.

    kind:   'chat'   free text
            'offer'  a price proposal the receiver can accept or decline
            'system' front-desk notices, trade confirmations, etc.
            'open'   the sender opened a conversation with the receiver (not shown to
                     anyone); text says where they clicked: floor, inbox or offers
            'start'  a conversation began; sender sent the first chat or offer,
                     text says which ('chat' or 'offer')
            'end'    a conversation ended; text is the reason:
                     'left'       sender pressed End conversation
                     'traded'     sender accepted an offer and the trade went through
                     'period_end' time ran out (sender/receiver are just the two traders)
    status (offers only): open, accepted, declined, withdrawn, replaced,
            expired (someone traded elsewhere / period ended), invalid
    """
    group = models.Link(Group)
    round_number = models.IntegerField()
    t = models.FloatField()               # seconds since the period started
    sender = models.IntegerField()        # id_in_group
    receiver = models.IntegerField()      # id_in_group
    kind = models.StringField()
    text = models.LongStringField()
    price = models.FloatField()
    status = models.StringField()
    resolved_t = models.FloatField()     # when an offer stopped being open


# ── Session settings helpers ──────────────────────────────────────────────────
def cfg(session, key, default):
    return session.config.get(key, default)


def tax_in_round(session, rn):
    return cfg(session, 'tax_amount', DEFAULT_TAX_AMOUNT) if rn == cfg(session, 'tax_round', DEFAULT_TAX_ROUND) else 0


def ceiling_in_round(session, rn):
    if rn == cfg(session, 'ceiling_round', DEFAULT_CEILING_ROUND):
        return cfg(session, 'ceiling_price', DEFAULT_CEILING_PRICE)
    return None


def policy_text(session, rn):
    tax = tax_in_round(session, rn)
    ceiling = ceiling_in_round(session, rn)
    parts = []
    if tax:
        parts.append(f'Sellers pay a tax of ${fmt(tax)} on every unit they sell.')
    if ceiling is not None:
        parts.append(f'Price ceiling: no trade may take place above ${fmt(ceiling)}.')
    return ' '.join(parts)


def fmt(x):
    if x is None:
        return ''
    x = float(x)
    return f'{x:.0f}' if x == int(x) else f'{x:.2f}'


# ── Session setup ─────────────────────────────────────────────────────────────
def creating_session(subsession: Subsession):
    session = subsession.session
    players = subsession.get_players()
    n = len(players)

    if subsession.round_number == 1:
        buyer_values, seller_costs = session_cards(session, n)
        session.vars['buyer_values'] = buyer_values
        session.vars['seller_costs'] = seller_costs
        # Roles are fixed for the whole session: one buyer per buyer card, one seller per seller card.
        roles = ['buyer'] * len(buyer_values) + ['seller'] * len(seller_costs)
        random.shuffle(roles)
        for p, r in zip(players, roles):
            p.participant.vars['market_role'] = r

    buyer_values = session.vars['buyer_values']
    seller_costs = session.vars['seller_costs']
    for p in players:
        p.market_role = p.participant.vars['market_role']

    # Collect the cards and reshuffle them among buyers and among sellers every period.
    for role, deck in (('buyer', buyer_values), ('seller', seller_costs)):
        group_players = [p for p in players if p.market_role == role]
        cards = list(deck)
        random.shuffle(cards)
        for p, card in zip(group_players, cards):
            p.card = card

    eq = equilibrium(buyer_values, seller_costs)
    for g in subsession.get_groups():
        g.deck_buyer_values = str(buyer_values)
        g.deck_seller_costs = str(seller_costs)
        if eq:
            g.eq_price_low, g.eq_price_high, g.eq_quantity_low, g.eq_quantity_high = eq

    # Each student gets a random "seat" on the trading floor in period 1 and keeps it
    # for the whole session, as students return to their own seats in the classroom.
    # Every screen shows the same map.
    if subsession.round_number == 1:
        pos = floor_positions(session.code, [p.id_in_group for p in players])
        for p in players:
            p.participant.vars['floor_pos'] = pos[p.id_in_group]
    for p in players:
        p.pos_x, p.pos_y = p.participant.vars['floor_pos']


def floor_positions(seed, ids):
    """Scatter traders over a grid of cells in random order, jittered within each cell."""
    rng = random.Random(seed)
    n = len(ids)
    cols = max(1, math.ceil(math.sqrt(n * 1.5)))
    rows = max(1, math.ceil(n / cols))
    cw, ch = FLOOR_W / cols, FLOOR_H / rows
    cells = list(range(cols * rows))
    rng.shuffle(cells)
    out = {}
    for pid, c in zip(sorted(ids), cells):
        x = (c % cols + 0.5) * cw + (rng.random() - 0.5) * cw * 0.35
        y = (c // cols + 0.5) * ch + (rng.random() - 0.5) * ch * 0.3
        out[pid] = (round(x, 1), round(y, 1))
    return out


def distance(a, b):
    return round(math.hypot(a.pos_x - b.pos_x, a.pos_y - b.pos_y), 1)


def closeness_rank(p, other, players):
    """1 if other is p's closest trader on the other side of the market, 2 if second closest, ..."""
    d = distance(p, other)
    return 1 + len([q for q in players if q.market_role != p.market_role and distance(p, q) < d])


def session_cards(session, n):
    """The session's card set: the class-size rule in cards.py, or exactly the
    buyer_values / seller_costs given in the session config (both must be given,
    with one card per student)."""
    given_b, given_s = session.config.get('buyer_values'), session.config.get('seller_costs')
    if given_b is None and given_s is None:
        return cards_for_class_size(n, session.config.get('odd_extra_role', 'buyer'))
    if given_b is None or given_s is None:
        raise ValueError('pit_market: give both buyer_values and seller_costs in the session config, or neither.')
    if len(given_b) + len(given_s) != n:
        raise ValueError(
            f'pit_market: the session config gives {len(given_b)} buyer values and {len(given_s)} seller costs '
            f'({len(given_b) + len(given_s)} cards) but the session has {n} participants. Give one card per '
            f'participant, or remove buyer_values and seller_costs to use the class-size rule in cards.py.')
    return sorted(given_b, reverse=True), sorted(given_s)


# ── Live market ───────────────────────────────────────────────────────────────
def display_names(group: Group):
    players = group.get_players()
    names = {}
    for p in players:
        raw = (p.participant.vars.get('display_name') or '').strip()
        names[p.id_in_group] = raw or f'Trader {p.id_in_group}'
    counts = {}
    for v in names.values():
        counts[v] = counts.get(v, 0) + 1
    return {pid: (f'{v} ({pid})' if counts[v] > 1 else v) for pid, v in names.items()}


def elapsed(group: Group):
    start = group.field_maybe_none('start_time') or time.time()
    return round(time.time() - start, 2)


def time_left(group: Group):
    start = group.field_maybe_none('start_time')
    if start is None:
        return C.TRADING_SECONDS
    return start + C.TRADING_SECONDS - time.time()


def group_msgs(group: Group):
    return sorted(Msg.filter(group=group), key=lambda m: m.id)


def public_state(group: Group):
    names = display_names(group)
    trades = sorted(
        [m for m in group_msgs(group) if m.kind == 'offer' and m.status == 'accepted'],
        key=lambda m: m.resolved_t,
    )
    return {
        'players': [
            {
                'id': p.id_in_group,
                'name': names[p.id_in_group],
                'role': p.market_role,
                'traded': p.traded,
                'busy': bool(p.busy_with),
                'x': p.pos_x,
                'y': p.pos_y,
            }
            for p in group.get_players()
        ],
        'board': [{'n': i + 1, 'price': m.price, 't': m.resolved_t} for i, m in enumerate(trades)],
    }


def personal_state(player: Player, public, msgs):
    me = player.id_in_group
    mine = [
        {
            'id': m.id, 'from': m.sender, 'to': m.receiver, 'kind': m.kind,
            'text': m.text, 'price': m.price, 'status': m.status, 't': m.t,
        }
        for m in msgs if (m.sender == me or m.receiver == me) and m.kind != 'open'
    ]
    return {
        'type': 'state',
        **public,
        'me': {
            'id': me,
            'traded': player.traded,
            'trade_price': player.field_maybe_none('trade_price'),
            'earnings': player.period_earnings,
            'busy_with': player.busy_with,
        },
        'msgs': mine,
    }


def states_for(group: Group, ids):
    public = public_state(group)
    msgs = group_msgs(group)
    return {pid: personal_state(group.get_player_by_id(pid), public, msgs) for pid in ids}


def error(player, text):
    return {player.id_in_group: {'type': 'error', 'text': text}}


def parse_price(raw):
    try:
        price = round(float(raw), 2)
    except (TypeError, ValueError):
        return None
    if price < 0 or price > MAX_PRICE:
        return None
    return price


def new_msg(group, sender, receiver, kind, text='', price=None, status=''):
    return Msg.create(
        group=group, round_number=group.round_number, t=elapsed(group),
        sender=sender, receiver=receiver, kind=kind, text=text,
        price=price if price is not None else -1, status=status, resolved_t=-1,
    )


def set_status(group, m, status):
    m.status = status
    m.resolved_t = elapsed(group)


def counterpart(player: Player, other_id):
    """The other trader, if this pair is allowed to negotiate."""
    try:
        other_id = int(other_id)
    except (TypeError, ValueError):
        return None
    if other_id == player.id_in_group:
        return None
    try:
        other = player.group.get_player_by_id(other_id)
    except Exception:
        return None
    if other.market_role == player.market_role:
        return None
    return other


def start_conversation(group, starter: Player, other: Player, how):
    starter.busy_with = other.id_in_group
    other.busy_with = starter.id_in_group
    new_msg(group, starter.id_in_group, other.id_in_group, 'start', text=how)


def end_conversation(group, ender: Player, reason):
    """End ender's current conversation: expire open offers between the two, log
    an 'end' event, and make both traders free again."""
    if not ender.busy_with:
        return None
    other = group.get_player_by_id(ender.busy_with)
    pair = {ender.id_in_group, other.id_in_group}
    for m in Msg.filter(group=group):
        if m.kind == 'offer' and m.status == 'open' and {m.sender, m.receiver} == pair:
            set_status(group, m, 'expired')
    new_msg(group, ender.id_in_group, other.id_in_group, 'end', text=reason)
    ender.busy_with = 0
    other.busy_with = 0
    return other


def busy_error(player: Player, other: Player):
    """Why player cannot send to other right now, or None. One conversation at a time."""
    names = display_names(player.group)
    if player.busy_with and player.busy_with != other.id_in_group:
        return (f'You are talking with {names[player.busy_with]}. End that conversation first '
                f'to talk with {names[other.id_in_group]}.')
    if other.busy_with and other.busy_with != player.id_in_group:
        return f'{names[other.id_in_group]} is talking with someone else right now.'
    return None


def live_trading(player: Player, data):
    result = _live_trading(player, data)
    if data.get('type') != 'get_state' and result:
        ids = [pid for pid, v in result.items() if v.get('type') == 'state']
        if ids:
            update_stats(player.group, ids)
    return result


def _live_trading(player: Player, data):
    group = player.group
    me = player.id_in_group
    action = data.get('type')

    if action == 'get_state':
        return states_for(group, [me])

    if time_left(group) <= 0:
        return error(player, 'The trading period is over.')

    if action == 'open':
        # Record that this student opened a conversation (clicked a dot, an inbox row
        # or an offer). Nobody is notified; this only goes into the data.
        try:
            other = group.get_player_by_id(int(data.get('to')))
        except Exception:
            return None
        if other.id_in_group == me:
            return None
        via = str(data.get('via') or '')[:10]
        new_msg(group, me, other.id_in_group, 'open', text=via)
        update_stats(group, [me])
        return None

    if player.traded:
        return error(player, 'You have already traded this period. Please wait for the period to end.')

    if action == 'chat':
        other = counterpart(player, data.get('to'))
        if other is None:
            return error(player, 'You can only talk with traders on the other side of the market.')
        if other.traded:
            return error(player, 'That trader has already traded and left the market.')
        text = str(data.get('text') or '').strip()[:MAX_CHAT_LENGTH]
        if not text:
            return None
        problem = busy_error(player, other)
        if problem:
            return error(player, problem)
        everyone = [p.id_in_group for p in group.get_players()]
        notify = [me, other.id_in_group]
        if not player.busy_with:
            start_conversation(group, player, other, 'chat')
            notify = everyone   # the floor shows both as busy
        new_msg(group, me, other.id_in_group, 'chat', text=text)
        return states_for(group, notify)

    if action == 'offer':
        other = counterpart(player, data.get('to'))
        if other is None:
            return error(player, 'You can only make offers to traders on the other side of the market.')
        if other.traded:
            return error(player, 'That trader has already traded and left the market.')
        price = parse_price(data.get('price'))
        if price is None:
            return error(player, f'Please enter a price between 0 and {MAX_PRICE}.')
        problem = busy_error(player, other)
        if problem:
            return error(player, problem)
        notify = [me, other.id_in_group]
        if not player.busy_with:
            start_conversation(group, player, other, 'offer')
            notify = [p.id_in_group for p in group.get_players()]
        # One open offer per person per conversation: a new one replaces the old.
        for m in Msg.filter(group=group):
            if m.sender == me and m.receiver == other.id_in_group and m.kind == 'offer' and m.status == 'open':
                set_status(group, m, 'replaced')
        new_msg(group, me, other.id_in_group, 'offer', price=price, status='open')
        return states_for(group, notify)

    if action == 'end':
        if not player.busy_with:
            return error(player, 'You are not in a conversation.')
        end_conversation(group, player, 'left')
        return states_for(group, [p.id_in_group for p in group.get_players()])

    if action in ('accept', 'decline', 'withdraw'):
        offers = [m for m in Msg.filter(group=group) if m.id == data.get('offer_id') and m.kind == 'offer']
        if not offers:
            return error(player, 'Offer not found.')
        offer = offers[0]
        if offer.status != 'open':
            return error(player, 'That offer is no longer open.')

        if action == 'withdraw':
            if offer.sender != me:
                return error(player, 'You can only withdraw your own offers.')
            set_status(group, offer, 'withdrawn')
            return states_for(group, [me, offer.receiver])

        if offer.receiver != me:
            return error(player, 'Only the person who received the offer can answer it.')
        if player.busy_with != offer.sender:
            set_status(group, offer, 'expired')
            return error(player, 'That conversation has ended, so the offer is no longer open.')
        if action == 'decline':
            set_status(group, offer, 'declined')
            return states_for(group, [me, offer.sender])

        return accept_offer(player, offer)

    return error(player, 'Unknown action.')


def accept_offer(player: Player, offer: Msg):
    group = player.group
    session = player.session
    rn = player.round_number
    other = group.get_player_by_id(offer.sender)
    if other.traded:
        set_status(group, offer, 'expired')
        return error(player, 'That trader has already traded.')

    buyer = player if player.market_role == 'buyer' else other
    seller = other if buyer is player else player
    price = offer.price
    tax = tax_in_round(session, rn)
    ceiling = ceiling_in_round(session, rn)

    # The front desk check, as in the paper version.
    problems = []
    if price < seller.card:
        problems.append("the price is below the seller's cost")
    if price > buyer.card:
        problems.append("the price is above the buyer's value")
    if ceiling is not None and price > ceiling:
        problems.append(f'the price is above the ${fmt(ceiling)} price ceiling')
    if problems:
        set_status(group, offer, 'invalid')
        new_msg(
            group, offer.sender, offer.receiver, 'system',
            text=f'Front desk: trade at ${fmt(price)} invalidated because {" and ".join(problems)}. '
                 'Cards returned — keep negotiating.',
        )
        return states_for(group, [buyer.id_in_group, seller.id_in_group])

    set_status(group, offer, 'accepted')
    end_conversation(group, player, 'traded')
    for p, partner in ((buyer, seller), (seller, buyer)):
        p.traded = True
        p.trade_price = price
        p.partner_id = partner.id_in_group
    buyer.period_earnings = buyer.card - price
    seller.tax_paid = tax
    seller.period_earnings = price - seller.card - tax
    buyer.payoff = buyer.period_earnings
    seller.payoff = seller.period_earnings

    new_msg(group, offer.sender, offer.receiver, 'system',
            text=f'Trade at ${fmt(price)} accepted and verified. It is now on the whiteboard.')

    # Both traders leave the market: close their other conversations.
    names = display_names(group)
    gone = {buyer.id_in_group, seller.id_in_group}
    for m in Msg.filter(group=group):
        if m.kind == 'offer' and m.status == 'open' and (m.sender in gone or m.receiver in gone):
            set_status(group, m, 'expired')
    talked = set()
    for m in Msg.filter(group=group):
        if m.kind not in ('chat', 'offer'):
            continue
        for a, b in ((m.sender, m.receiver), (m.receiver, m.sender)):
            if a in gone and b not in gone:
                talked.add((a, b))
    for a, b in sorted(talked):
        new_msg(group, a, b, 'system', text=f'{names[a]} has made a trade and left the market.')

    return states_for(group, [p.id_in_group for p in group.get_players()])


def close_period(group: Group):
    for p in sorted(group.get_players(), key=lambda q: q.id_in_group):
        if p.busy_with:
            end_conversation(group, p, 'period_end')
    for m in Msg.filter(group=group):
        if m.kind == 'offer' and m.status == 'open':
            set_status(group, m, 'expired')
    update_stats(group, [p.id_in_group for p in group.get_players()])


def update_stats(group: Group, ids):
    """Recompute the bargaining measures (players in ids) and the period's market results."""
    msgs = group_msgs(group)
    accepted = sorted([m for m in msgs if m.kind == 'offer' and m.status == 'accepted'], key=lambda m: m.resolved_t)
    players = group.get_players()
    for pid in ids:
        p = group.get_player_by_id(pid)
        others = [q for q in players if q.market_role != p.market_role]
        if others:
            p.nearest_other_side_dist = min(distance(p, q) for q in others)
        opens = [m for m in msgs if m.sender == pid and m.kind == 'open']
        p.traders_opened = len({m.receiver for m in opens})
        opens_other_side = [m for m in opens if group.get_player_by_id(m.receiver).market_role != p.market_role]
        if opens_other_side:
            first = opens_other_side[0]
            q = group.get_player_by_id(first.receiver)
            p.first_open_time = first.t
            p.first_open_dist = distance(p, q)
            p.first_open_rank = closeness_rank(p, q, players)
        sent = [m for m in msgs if m.sender == pid and m.kind in ('chat', 'offer')]
        got = [m for m in msgs if m.receiver == pid and m.kind in ('chat', 'offer')]
        my_offers = [m for m in sent if m.kind == 'offer']
        their_offers = [m for m in got if m.kind == 'offer']
        p.partners_contacted = len({m.receiver for m in sent})
        p.conversations = len({m.receiver for m in sent} | {m.sender for m in got})
        p.chats_sent = len([m for m in sent if m.kind == 'chat'])
        p.chats_received = len([m for m in got if m.kind == 'chat'])
        p.offers_sent = len(my_offers)
        p.offers_received = len(their_offers)
        p.offers_declined_by_me = len([m for m in their_offers if m.status == 'declined'])
        p.my_offers_declined = len([m for m in my_offers if m.status == 'declined'])
        p.offers_withdrawn = len([m for m in my_offers if m.status == 'withdrawn'])
        p.invalid_trades = len([m for m in my_offers + their_offers if m.status == 'invalid'])
        if sent:
            first = min(sent, key=lambda m: m.id)
            q = group.get_player_by_id(first.receiver)
            p.first_contact_time = first.t
            p.first_contact_dist = distance(p, q)
            p.first_contact_rank = closeness_rank(p, q, players)
            contacted = [group.get_player_by_id(i) for i in {m.receiver for m in sent}]
            p.mean_contact_dist = round(statistics.mean(distance(p, q) for q in contacted), 1)
        if my_offers:
            first = min(my_offers, key=lambda m: m.id)
            p.first_offer_price = first.price
            p.first_offer_time = first.t
            p.first_offer_margin = round(first.price - p.card if p.market_role == 'seller' else p.card - first.price, 2)
        starts = [m for m in msgs if m.kind == 'start' and pid in (m.sender, m.receiver)]
        ends = [m for m in msgs if m.kind == 'end' and pid in (m.sender, m.receiver)]
        p.conversations_started = len([m for m in starts if m.sender == pid])
        p.conversations_had = len(starts)
        p.conversations_ended_by_me = len([m for m in ends if m.sender == pid and m.text == 'left'])
        durations = []
        for st in starts:
            pair = {st.sender, st.receiver}
            end = next((e for e in ends if e.id > st.id and {e.sender, e.receiver} == pair), None)
            if end is not None:
                durations.append(end.t - st.t)
        if durations:
            p.mean_conversation_seconds = round(statistics.mean(durations), 2)
        for i, m in enumerate(accepted):
            if pid in (m.sender, m.receiver):
                p.trade_time = m.resolved_t
                p.trade_order = i + 1
                p.trade_offer_mine = m.sender == pid
                partner = group.get_player_by_id(m.receiver if m.sender == pid else m.sender)
                p.partner_dist = distance(p, partner)
                p.partner_rank = closeness_rank(p, partner, players)

    summary = round_summary(group, group.session)
    group.policy = summary['policy']
    group.num_trades = summary['trades']
    group.mean_price = summary['mean']
    group.sd_price = summary['sd']
    group.min_price = summary['low']
    group.max_price = summary['high']
    group.total_surplus = summary['total_surplus']
    group.max_surplus = summary['max_surplus']
    group.efficiency = round(summary['total_surplus'] / summary['max_surplus'], 4) if summary['max_surplus'] else None
    group.num_chats = len([m for m in msgs if m.kind == 'chat'])
    group.num_offers = len([m for m in msgs if m.kind == 'offer'])
    group.num_invalid = len([m for m in msgs if m.kind == 'offer' and m.status == 'invalid'])
    group.num_conversations = len([m for m in msgs if m.kind == 'start'])


# ── Benchmarks (for results and the admin report) ─────────────────────────────
def round_summary(group: Group, session):
    players = group.get_players()
    rn = group.round_number
    buyers = [p for p in players if p.market_role == 'buyer']
    sellers = [p for p in players if p.market_role == 'seller']
    traded_buyers = [p for p in buyers if p.traded]
    prices = [p.trade_price for p in traded_buyers]
    total = sum(p.period_earnings for p in players if p.traded) + sum(p.tax_paid for p in sellers if p.traded)
    best = max_surplus([p.card for p in buyers], [p.card for p in sellers], tax_in_round(session, rn))
    return dict(
        round=rn,
        policy=policy_text(session, rn) or 'Baseline',
        trades=len(prices),
        mean=round(statistics.mean(prices), 2) if prices else None,
        sd=round(statistics.stdev(prices), 2) if len(prices) > 1 else None,
        low=min(prices) if prices else None,
        high=max(prices) if prices else None,
        prices=', '.join(fmt(x) for x in prices),
        total_surplus=round(total, 2),
        max_surplus=best,
        efficiency=f'{100 * total / best:.0f}%' if best else '—',
    )


def vars_for_admin_report(subsession: Subsession):
    rows = []
    for ss in subsession.in_all_rounds():
        groups = ss.get_groups()
        if groups and groups[0].field_maybe_none('start_time') is not None:
            rows.append(round_summary(groups[0], ss.session))
    return dict(rows=rows)


# ── Pages ─────────────────────────────────────────────────────────────────────
class EnterName(Page):
    form_model = 'player'
    form_fields = ['name_entry']

    @staticmethod
    def is_displayed(player: Player):
        return player.round_number == 1

    @staticmethod
    def error_message(player, values):
        if not values['name_entry'].strip():
            return 'Please enter a name.'

    @staticmethod
    def before_next_page(player: Player, timeout_happened):
        name = player.name_entry.strip()[:20]
        player.participant.vars['display_name'] = name
        player.participant.full_name = name


class Introduction(Page):
    @staticmethod
    def is_displayed(player: Player):
        return player.round_number == 1

    @staticmethod
    def vars_for_template(player: Player):
        return dict(role=player.market_role)


def set_start(group: Group):
    group.start_time = time.time()


class WaitToStart(WaitPage):
    title_text = 'Waiting for the period to start'
    body_text = 'Trading begins as soon as everyone is ready. New cards are being dealt.'
    after_all_players_arrive = 'set_start'


class Trading(Page):
    timer_text = 'Time left in this trading period:'
    @staticmethod
    def live_method(player: Player, data):
        return live_trading(player, data)

    @staticmethod
    def get_timeout_seconds(player: Player):
        return max(time_left(player.group), 1)

    @staticmethod
    def vars_for_template(player: Player):
        return dict(
            role=player.market_role,
            card=player.card,
            policy=policy_text(player.session, player.round_number),
        )

    @staticmethod
    def js_vars(player: Player):
        return dict(
            me=player.id_in_group,
            role=player.market_role,
            card=player.card,
            round=player.round_number,
            tax=tax_in_round(player.session, player.round_number),
            ceiling=ceiling_in_round(player.session, player.round_number),
            session_code=player.session.code,
        )


def close_and_wait(group: Group):
    close_period(group)


class ResultsWaitPage(WaitPage):
    title_text = 'The trading period is over'
    body_text = 'Waiting for everyone to finish…'
    after_all_players_arrive = 'close_and_wait'


class Results(Page):
    timeout_seconds = 60

    @staticmethod
    def vars_for_template(player: Player):
        summary = round_summary(player.group, player.session)
        return dict(
            role=player.market_role,
            card=player.card,
            price=fmt(player.field_maybe_none('trade_price')),
            earnings=fmt(player.period_earnings),
            tax=fmt(player.tax_paid),
            total=fmt(sum(p.period_earnings for p in player.in_all_rounds())),
            summary=summary,
            board=', '.join('$' + fmt(m.price) for m in sorted(
                (m for m in Msg.filter(group=player.group) if m.kind == 'offer' and m.status == 'accepted'),
                key=lambda m: m.resolved_t)),
        )


class Survey(Page):
    form_model = 'player'
    form_fields = ['survey_a', 'survey_b', 'survey_c', 'survey_d']

    @staticmethod
    def is_displayed(player: Player):
        return player.round_number == C.NUM_ROUNDS


class FinalResults(Page):
    @staticmethod
    def is_displayed(player: Player):
        return player.round_number == C.NUM_ROUNDS

    @staticmethod
    def vars_for_template(player: Player):
        rows = [
            dict(
                round=p.round_number,
                card=p.card,
                price=fmt(p.field_maybe_none('trade_price')) if p.traded else '—',
                earnings=fmt(p.period_earnings),
            )
            for p in player.in_all_rounds()
        ]
        return dict(
            rows=rows,
            role=player.market_role,
            total=fmt(sum(p.period_earnings for p in player.in_all_rounds())),
        )


page_sequence = [
    EnterName, Introduction, WaitToStart, Trading, ResultsWaitPage, Results, Survey, FinalResults,
]


# ── Data export: every bargaining event, one row each ─────────────────────────
def custom_export(players):
    yield [
        'session', 'round', 'policy', 'event_id', 't_seconds', 'event', 'sender_id', 'sender_name', 'sender_role',
        'sender_card', 'receiver_id', 'receiver_name', 'receiver_role', 'receiver_card',
        'price', 'offer_status', 'offer_resolved_t', 'text',
        'sender_x', 'sender_y', 'receiver_x', 'receiver_y', 'distance', 'receiver_closeness_rank',
    ]
    seen = set()
    for p in players:
        g = p.group
        if g.id in seen:
            continue
        seen.add(g.id)
        by_id = {q.id_in_group: q for q in g.get_players()}

        def who(pid):
            q = by_id.get(pid)
            if q is None:
                return ['', '', '']
            return [q.participant.vars.get('display_name', ''), q.market_role, q.field_maybe_none('card')]

        def where(a, b):
            pa, pb = by_id.get(a), by_id.get(b)
            if pa is None or pb is None or pa.field_maybe_none('pos_x') is None:
                return ['', '', '', '', '', '']
            rank = closeness_rank(pa, pb, list(by_id.values())) if pa.market_role != pb.market_role else ''
            return [pa.pos_x, pa.pos_y, pb.pos_x, pb.pos_y, distance(pa, pb), rank]

        rows = []
        for m in Msg.filter(group=g):
            rows.append((m.t, m.id, [
                g.session.code, g.round_number, policy_text(g.session, g.round_number) or 'Baseline',
                m.id, m.t, m.kind, m.sender, *who(m.sender),
                m.receiver, *who(m.receiver), '' if m.price < 0 else m.price, m.status,
                '' if (m.resolved_t is None or m.resolved_t < 0) else m.resolved_t, m.text,
                *where(m.sender, m.receiver),
            ]))
        for _, _, row in sorted(rows, key=lambda r: (r[0], r[1])):
            yield row
