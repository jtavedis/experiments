import asyncio
import inspect

from otree.api import Bot, Submission, expect

from . import *
from .cards import cards_for_class_size, equilibrium


def check_card_rule():
    """For every class size 8-40: $6 is a competitive price and the deck fits the class."""
    for n in range(8, 41):
        for odd_role in ('buyer', 'seller'):
            b, s = cards_for_class_size(n, odd_role)
            expect(len(b) + len(s), n)
            expect(len(b), n // 2 + (1 if n % 2 and odd_role == 'buyer' else 0))
            p_lo, p_hi, _, _ = equilibrium(b, s)
            expect(p_lo <= 6 <= p_hi, True)
    # 18 students get exactly the base deck
    expect(cards_for_class_size(18), ([10, 9, 9, 8, 8, 7, 7, 6, 6], [2, 3, 3, 4, 5, 5, 6, 6, 7]))


class PlayerBot(Bot):
    def play_round(self):
        p, g = self.player, self.group
        if self.round_number == 1:
            if p.id_in_group == 1:
                check_card_rule()
            # The session's card set matches the roles, and is stored for the data.
            players = g.get_players()
            n_buyers = len([q for q in players if q.market_role == 'buyer'])
            expect(len(self.session.vars['buyer_values']), n_buyers)
            expect(len(self.session.vars['seller_costs']), len(players) - n_buyers)
            yield EnterName, dict(name_entry=f'Bot{p.id_in_group}')
            yield Introduction
        # Same card set every period, only reshuffled.
        buyers_cards = sorted(q.card for q in g.get_players() if q.market_role == 'buyer')
        expect(buyers_cards, sorted(self.session.vars['buyer_values']))
        expect(g.deck_buyer_values, str(self.session.vars['buyer_values']))
        expect(g.eq_price_low <= 6 <= g.eq_price_high, True)

        yield Submission(Trading, check_html=False, timeout_happened=True)

        # Bargaining measures and period results are filled in for the standard export.
        expect(p.conversations >= p.partners_contacted, True)
        expect(p.field_maybe_none('pos_x') is not None, True)
        if self.round_number > 1:
            prev = p.in_round(1)
            expect((p.pos_x, p.pos_y), (prev.pos_x, prev.pos_y))   # same seat every period
        if p.partners_contacted:
            expect(p.first_contact_rank >= 1 and p.mean_contact_dist >= 0, True)
        if p.traded:
            expect(p.partner_rank >= 1, True)
            expect(p.trade_order >= 1, True)
            expect(p.trade_time >= 0, True)
        if p.offers_sent:
            expect(p.field_maybe_none('first_offer_price') is not None, True)
        expect(g.num_trades, len([q for q in g.get_players() if q.traded]) // 2)
        expect(g.max_surplus >= 0, True)
        yield Results
        # Checked after the wait page that closes the period: the end of the period ends
        # every conversation, so every 'start' event has a later 'end' for the same pair.
        if p.id_in_group == 1:
            events = sorted((m for m in Msg.filter(group=g) if m.kind in ('start', 'end')), key=lambda m: m.id)
            for st in [m for m in events if m.kind == 'start']:
                pair = {st.sender, st.receiver}
                expect(any(e.kind == 'end' and e.id > st.id and {e.sender, e.receiver} == pair for e in events), True)
        expect(p.conversations_had >= p.conversations_started, True)
        if self.round_number == C.NUM_ROUNDS and p.id_in_group == 1:
            ends = [m for m in Msg.filter(group=g) if m.kind == 'end']
            if len([q for q in g.get_players() if not q.traded]) >= 2:
                # the ceiling test leaves one conversation open on purpose
                expect('period_end' in {m.text for m in ends}, True)
        if self.round_number == C.NUM_ROUNDS:
            yield Survey, dict(survey_a=4, survey_b=3, survey_c=4, survey_d=2)
            yield Submission(FinalResults, check_html=False)


def call_live_method(method, round_number, **kwargs):
    def send(pid, **data):
        res = method(pid, data)
        if inspect.isasyncgen(res):
            # oTree 6 wraps live methods in an async generator
            async def drain():
                return [x async for x in res]
            items = asyncio.new_event_loop().run_until_complete(drain())
            res = items[-1] if items else None
        return res or {}

    def state(pid):
        return send(pid, type='get_state')[pid]

    st = state(1)
    everyone = {p['id'] for p in st['players']}
    buyers = [p['id'] for p in st['players'] if p['role'] == 'buyer']
    sellers = [p['id'] for p in st['players'] if p['role'] == 'seller']
    b, s = buyers[0], sellers[0]
    b2 = buyers[1] if len(buyers) > 1 else None
    s2 = sellers[1] if len(sellers) > 1 else None

    # Nothing about prices or cards is public.
    pub = [p for p in st['players'] if p['id'] == s][0]
    expect(set(pub), {'id', 'name', 'role', 'traded', 'busy', 'x', 'y'})
    expect(send(s, type='post_price', price='7.5')[s]['type'], 'error')

    # Same-side chat is refused; opening a conversation is recorded silently.
    if b2:
        expect(send(b, type='chat', to=b2, text='hi')[b]['type'], 'error')
    expect(send(b, type='open', to=s, via='floor'), {})
    expect([m for m in state(s)['msgs'] if m['kind'] == 'open'], [])
    expect(send(b, type='end')[b]['type'], 'error')   # not in a conversation yet

    # The first chat starts a conversation: both are busy, and everyone's floor shows it.
    r = send(b, type='chat', to=s, text='what would you sell at?')
    expect(set(r), everyone)
    expect(r[b]['me']['busy_with'], s)
    expect(r[s]['me']['busy_with'], b)
    expect({p['id'] for p in r[b]['players'] if p['busy']}, {b, s})
    expect([m['kind'] for m in r[s]['msgs']][-2:], ['start', 'chat'])

    # A busy trader can neither receive from nor send to a third trader (server-side).
    if b2:
        r = send(b2, type='chat', to=s, text='hi')
        expect(r[b2]['type'], 'error')
        expect('talking with someone else' in r[b2]['text'], True)
        expect(send(b2, type='offer', to=s, price=6)[b2]['type'], 'error')
        r = send(s, type='chat', to=b2, text='hi')
        expect(r[s]['type'], 'error')
        expect('End that conversation first' in r[s]['text'], True)
        expect(send(s, type='offer', to=b2, price=6)[s]['type'], 'error')
    if s2:
        expect(send(b, type='offer', to=s2, price=6)[b]['type'], 'error')
        expect(send(b, type='chat', to=s2, text='hi')[b]['type'], 'error')
    # Viewing is still allowed while busy.
    if b2:
        expect(send(b2, type='open', to=s, via='floor'), {})

    # Front desk: an invalid trade does not end the conversation.
    send(b, type='offer', to=s, price=50)
    offer = [m for m in state(s)['msgs'] if m['kind'] == 'offer'][-1]
    r = send(s, type='accept', offer_id=offer['id'])
    expect([m for m in r[s]['msgs'] if m['id'] == offer['id']][0]['status'], 'invalid')
    expect(r[s]['me']['busy_with'], b)

    # A new offer replaces the old one; only the receiver may accept.
    send(b, type='offer', to=s, price=1)
    send(b, type='offer', to=s, price=2)
    offers = [m for m in state(b)['msgs'] if m['kind'] == 'offer']
    expect(offers[-2]['status'], 'replaced')
    open_offer = offers[-1]['id']
    expect(send(b, type='accept', offer_id=open_offer)[b]['type'], 'error')

    # Ending a conversation expires its open offers and frees both traders.
    r = send(s, type='end')
    expect(set(r), everyone)
    expect(r[s]['me']['busy_with'], 0)
    expect(r[b]['me']['busy_with'], 0)
    expect([m for m in r[b]['msgs'] if m['id'] == open_offer][0]['status'], 'expired')
    last_end = [m for m in r[b]['msgs'] if m['kind'] == 'end'][-1]
    expect((last_end['from'], last_end['text']), (s, 'left'))
    expect(send(s, type='accept', offer_id=open_offer)[s]['type'], 'error')
    expect([p['id'] for p in r[b]['players'] if p['busy']], [])

    # A trade ends the conversation. Try pairs until one trades at $6.
    traded = None
    for seller in sellers:
        for buyer in buyers:
            if state(buyer)['me']['traded']:
                continue
            send(buyer, type='offer', to=seller, price=6)
            o = [m for m in state(seller)['msgs']
                 if m['kind'] == 'offer' and m['status'] == 'open' and m['from'] == buyer]
            if not o:
                continue
            r = send(seller, type='accept', offer_id=o[-1]['id'])
            if r[seller]['me']['traded']:
                traded = (buyer, seller)
                break
            send(seller, type='end')
        if traded:
            break
    expect(traded is not None, True)
    buyer, seller = traded
    r = state(seller)
    expect(r['me']['busy_with'], 0)
    expect(state(buyer)['me']['busy_with'], 0)
    last_end = [m for m in r['msgs'] if m['kind'] == 'end'][-1]
    expect((last_end['from'], last_end['text']), (seller, 'traded'))
    expect(len(r['board']), 1)
    expect(send(seller, type='chat', to=buyer, text='x')[seller]['type'], 'error')
    expect(send(buyer, type='end')[buyer]['type'], 'error')

    # Price ceiling round: a trade above the ceiling is invalidated. That conversation is
    # left open so the end of the period has to close it.
    free_b = [x for x in buyers if not state(x)['me']['traded']]
    free_s = [x for x in sellers if not state(x)['me']['traded']]
    if round_number == 8 and free_b and free_s:
        send(free_b[0], type='offer', to=free_s[0], price=6.5)
        o = [m for m in state(free_s[0])['msgs'] if m['kind'] == 'offer' and m['status'] == 'open'][-1]
        r = send(free_s[0], type='accept', offer_id=o['id'])
        expect('invalidated' in r[free_s[0]]['msgs'][-1]['text'], True)
        expect(r[free_s[0]]['me']['traded'], False)
        expect(r[free_s[0]]['me']['busy_with'], free_b[0])
