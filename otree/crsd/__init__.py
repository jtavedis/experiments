import random
from otree.api import *

doc = """
Experiment 7 — Collective-risk social dilemma (Holt card game), whole class, anonymous.

Part 1: two hypothetical lotteries. Part 2: the card game.

Each player holds 4 cards: 2 red, 2 black. Each round they play EXACTLY 2
cards onto a common stack and keep the other 2:

  earnings = $6 * (red cards you KEPT) + $1 * (total red cards in the stack)

Phases (the instructor stops the class before each one):
  Rounds 1-4   standard public good, no risk.
  Rounds 5-8   20% risk. If the class puts at least N red cards on the stack
               (N = number of students) the round is safe; otherwise one
               class-wide number 1-10 is drawn and 1-2 wipes everyone to $0.
  Rounds 9-12  same, 80% risk (1-8 wipes out).

The threshold always equals the number of students in the session, so the app
works for any class size (18, 19, 20, ...).

Instructor pauses: the instructions page (before round 1) and the two
"structure has changed" pages (before rounds 5 and 9) have no Next button.
Students wait there while you explain. When every student is on that page
(Monitor tab), click "Advance slowest participants" to start the round.
It moves at most 20 students per click, so click twice for 21-40 students.
"""

# ── Phase / payoff parameters ─────────────────────────────────────────────────
STANDARD_ROUNDS = 4   # rounds 1-4
RISK1_ROUNDS    = 4   # rounds 5-8
RISK2_ROUNDS    = 4   # rounds 9-12

DOLLARS_PER_RED_KEPT = 6    # $6 per red card you keep
DOLLARS_PER_RED_IN_STACK = 1  # $1 per red card collected in the stack

CARDS_PLAYED = 2   # each player plays exactly 2 of their 4 cards
RED_CARDS_HELD = 2  # each player starts with 2 red, 2 black

# Threshold: the class must put at least this many RED cards on the stack to make a
# risky round safe. It equals the number of students (one red card each on average),
# so it adapts to the class size: 18 students -> 18, 20 students -> 20.

# Risk roll: one number 1..10 for the whole class. A draw <= WIPEOUT_MAX wipes out the round.
RISK1_WIPEOUT_MAX = 2   # rounds 5-8:  draws 1-2 -> wipeout (20%)
RISK2_WIPEOUT_MAX = 8   # rounds 9-12: draws 1-8 -> wipeout (80%)


# ── Constants ─────────────────────────────────────────────────────────────────
class C(BaseConstants):
    NAME_IN_URL = 'public_goods'
    PLAYERS_PER_GROUP = None   # whole class in a single group
    NUM_ROUNDS = STANDARD_ROUNDS + RISK1_ROUNDS + RISK2_ROUNDS   # 12


# ── Models ────────────────────────────────────────────────────────────────────
LIKERT = [[1, '1 strongly disagree'], [2, '2 disagree'], [3, '3 agree'], [4, '4 strongly agree']]


class Subsession(BaseSubsession):
    pass


def creating_session(subsession: Subsession):
    for g in subsession.get_groups():
        g.num_students = len(g.get_players())
        g.threshold = g.num_students
        g.risk_pct = wipeout_threshold(subsession.round_number) * 10


class Group(BaseGroup):
    num_students = models.IntegerField(initial=0)
    threshold = models.IntegerField(initial=0, doc='red cards needed to make a risky round safe (= num_students)')
    risk_pct = models.IntegerField(initial=0, doc='chance of a wipeout if the threshold is missed (0 in rounds 1-4)')
    total_red_in_stack = models.IntegerField(initial=0)
    threshold_met = models.BooleanField(initial=False)
    risk_roll = models.IntegerField(initial=0)        # 0 = no roll happened
    wiped_out = models.BooleanField(initial=False)


class Player(BasePlayer):
    name_entry = models.StringField(label="Please enter your name:")
    # ── Lottery choices (Part 1) ──────────────────────────────────────────
    lottery1 = models.IntegerField(
        label="How many tickets do you buy?",
        choices=[[1, 'I buy 1 ticket'], [2, 'I buy 2 tickets'],
                 [3, 'I buy 3 tickets'], [4, 'I buy 4 tickets']],
    )
    lottery2 = models.IntegerField(
        label="How many tickets do you buy?",
        choices=[[1, 'I buy 1 ticket'], [2, 'I buy 2 tickets'],
                 [3, 'I buy 3 tickets'], [4, 'I buy 4 tickets']],
    )
    # Each round the player plays EXACTLY 2 of their 4 cards (2 red, 2 black).
    # The choice is the COMPOSITION of the 2 played cards, captured as how many
    # of them are red:
    #   0 -> played 2 black  (kept 2 red)
    #   1 -> played 1 red + 1 black (kept 1 red)
    #   2 -> played 2 red    (kept 0 red)
    # red kept = RED_CARDS_HELD - red_contributed  (drives the player's own $6/card).
    red_contributed = models.IntegerField(
        label="Which two cards will you play onto the stack?",
        choices=[[0, 'Play 2 black (keep both red)'],
                 [1, 'Play 1 red + 1 black (keep 1 red)'],
                 [2, 'Play 2 red (keep no red)']],
    )
    period_earnings = models.IntegerField(initial=0)
    # ── Feedback (end of experiment) ──────────────────────────────────────
    survey_a = models.IntegerField(label='a. I enjoyed this activity.', choices=LIKERT, widget=widgets.RadioSelectHorizontal)
    survey_b = models.IntegerField(label='b. This experiment contributed to my learning of the subject matter.', choices=LIKERT, widget=widgets.RadioSelectHorizontal)
    survey_c = models.IntegerField(label='c. I interacted with other students during this activity.', choices=LIKERT, widget=widgets.RadioSelectHorizontal)
    survey_d = models.IntegerField(label='d. I stayed focused on the activity for most of the class.', choices=LIKERT, widget=widgets.RadioSelectHorizontal)
    survey_comment = models.LongStringField(label='Optional: one thing you liked or disliked about this activity.', blank=True)


# ── Helpers ───────────────────────────────────────────────────────────────────
def phase_of(round_number: int) -> int:
    """1 = standard, 2 = 20% risk, 3 = 80% risk."""
    if round_number <= STANDARD_ROUNDS:
        return 1
    if round_number <= STANDARD_ROUNDS + RISK1_ROUNDS:
        return 2
    return 3


def is_risky(round_number: int) -> bool:
    return phase_of(round_number) in (2, 3)


def wipeout_threshold(round_number: int) -> int:
    """The max RNG value (out of 10) that triggers a wipeout this round."""
    if phase_of(round_number) == 2:
        return RISK1_WIPEOUT_MAX
    if phase_of(round_number) == 3:
        return RISK2_WIPEOUT_MAX
    return 0


# ── Payoff calculation (runs once for the whole group) ────────────────────────
def set_payoffs(group: Group):
    players = group.get_players()
    rn = group.round_number

    # Each player contributes p.red_contributed red cards to the stack.
    total_red = sum(p.red_contributed for p in players)
    group.total_red_in_stack = total_red
    group.num_students = len(players)
    group.threshold = len(players)

    # Provisional earnings (before any wipeout):
    #   $6 per red KEPT + $1 per red in the whole stack.
    for p in players:
        red_kept = RED_CARDS_HELD - p.red_contributed
        p.period_earnings = (
            DOLLARS_PER_RED_KEPT * red_kept
            + DOLLARS_PER_RED_IN_STACK * total_red
        )

    # Risk resolution for rounds 5-12.
    if is_risky(rn):
        group.threshold_met = (total_red >= group.threshold)
        if group.threshold_met:
            # Threshold reached -> the round is completely safe.
            group.wiped_out = False
            group.risk_roll = 0
        else:
            # One class-wide draw decides the fate of everyone.
            roll = random.randint(1, 10)
            group.risk_roll = roll
            group.wiped_out = (roll <= wipeout_threshold(rn))
            if group.wiped_out:
                for p in players:
                    p.period_earnings = 0
    else:
        group.threshold_met = False
        group.wiped_out = False
        group.risk_roll = 0

    # Record payoff (oTree accumulates player.payoff into participant.payoff).
    for p in players:
        p.payoff = p.period_earnings


# ── Pages ─────────────────────────────────────────────────────────────────────
class EnterName(Page):
    form_model = 'player'
    form_fields = ['name_entry']

    @staticmethod
    def is_displayed(player: Player):
        return player.round_number == 1

    @staticmethod
    def before_next_page(player: Player, timeout_happened):
        player.participant.full_name = player.name_entry


class Lottery1(Page):
    form_model = 'player'
    form_fields = ['lottery1']

    @staticmethod
    def is_displayed(player: Player):
        return player.round_number == 1

    @staticmethod
    def error_message(player: Player, values):
        if values.get('lottery1') not in (1, 2, 3, 4):
            return 'Please choose how many tickets you would buy.'


class Lottery2(Page):
    form_model = 'player'
    form_fields = ['lottery2']

    @staticmethod
    def is_displayed(player: Player):
        return player.round_number == 1

    @staticmethod
    def error_message(player: Player, values):
        if values.get('lottery2') not in (1, 2, 3, 4):
            return 'Please choose how many tickets you would buy.'


class Introduction(Page):
    @staticmethod
    def is_displayed(player: Player):
        return player.round_number == 1

    @staticmethod
    def vars_for_template(player: Player):
        return dict(
            threshold_n=player.group.threshold,
            dollars_per_red_kept=DOLLARS_PER_RED_KEPT,
            standard_rounds=STANDARD_ROUNDS,
            second_change=STANDARD_ROUNDS + RISK1_ROUNDS,
        )


class PhaseChange(Page):
    """Shown before round 5 (40% risk begins) and round 9 (90% risk begins)."""

    @staticmethod
    def is_displayed(player: Player):
        rn = player.round_number
        return rn == STANDARD_ROUNDS + 1 or rn == STANDARD_ROUNDS + RISK1_ROUNDS + 1

    @staticmethod
    def vars_for_template(player: Player):
        rn = player.round_number
        ph = phase_of(rn)
        return dict(
            phase=ph,
            risk_pct=wipeout_threshold(rn) * 10,
            wipeout_max=wipeout_threshold(rn),
            threshold_n=player.group.threshold,
            start_round=rn,
            end_round=rn + (RISK1_ROUNDS if ph == 2 else RISK2_ROUNDS) - 1,
            prev_risk_pct=RISK1_WIPEOUT_MAX * 10,
        )


class Decision(Page):
    form_model = 'player'
    form_fields = ['red_contributed']

    @staticmethod
    def vars_for_template(player: Player):
        rn = player.round_number
        ph = phase_of(rn)
        risky = is_risky(rn)
        risk_pct = wipeout_threshold(rn) * 10
        return dict(
            phase=ph,
            risky=risky,
            risk_pct=risk_pct,
            threshold_n=player.group.threshold,
            dollars_per_red_kept=DOLLARS_PER_RED_KEPT,
            phase_first=1 if ph == 1 else (STANDARD_ROUNDS + 1 if ph == 2 else STANDARD_ROUNDS + RISK1_ROUNDS + 1),
            phase_last=STANDARD_ROUNDS if ph == 1 else (STANDARD_ROUNDS + RISK1_ROUNDS if ph == 2 else C.NUM_ROUNDS),
        )

    @staticmethod
    def error_message(player: Player, values):
        if values.get('red_contributed') not in (0, 1, 2):
            return 'Please choose which two cards to play.'


class ResultsWaitPage(WaitPage):
    wait_for_all_groups = False
    after_all_players_arrive = 'set_payoffs'
    title_text = 'Waiting for the rest of the class…'
    body_text  = 'Please wait until everyone has played their cards.'

class RiskReveal(Page):
    """Suspense screen: only on risky rounds where the threshold was missed."""

    @staticmethod
    def is_displayed(player: Player):
        g = player.group
        return is_risky(player.round_number) and not g.threshold_met

    @staticmethod
    def vars_for_template(player: Player):
        g = player.group
        rn = player.round_number
        return dict(
            total_red_in_stack=g.total_red_in_stack,
            threshold_n=player.group.threshold,
            risk_pct=wipeout_threshold(rn) * 10,
            wipeout_max=wipeout_threshold(rn),   # roll <= this = wipeout
            risk_roll=g.risk_roll,  # the already-decided result
            wiped_out=g.wiped_out,
            wiped_out_js='true' if g.wiped_out else 'false',
        )


class Results(Page):
    @staticmethod
    def vars_for_template(player: Player):
        group = player.group
        rn = player.round_number
        ph = phase_of(rn)
        cum = sum(p.period_earnings for p in player.in_all_rounds())
        return dict(
            phase=ph,
            risky=is_risky(rn),
            red_kept=RED_CARDS_HELD - player.red_contributed,
            red_contributed=player.red_contributed,
            total_red_in_stack=group.total_red_in_stack,
            threshold_n=player.group.threshold,
            threshold_met=group.threshold_met,
            risk_roll=group.risk_roll,
            wiped_out=group.wiped_out,
            risk_pct=wipeout_threshold(rn) * 10,
            period_earnings=player.period_earnings,
            cumulative_earnings=cum,
            is_last=(rn == C.NUM_ROUNDS),
        )


class Survey(Page):
    form_model = 'player'
    form_fields = ['survey_a', 'survey_b', 'survey_c', 'survey_d', 'survey_comment']

    @staticmethod
    def is_displayed(player: Player):
        return player.round_number == C.NUM_ROUNDS


class FinalResults(Page):
    @staticmethod
    def is_displayed(player: Player):
        return player.round_number == C.NUM_ROUNDS

    @staticmethod
    def vars_for_template(player: Player):
        rows = []
        for p in player.in_all_rounds():
            g = p.group
            rows.append(dict(
                round=p.round_number,
                phase=phase_of(p.round_number),
                red_kept=RED_CARDS_HELD - p.red_contributed,
                red_contributed=p.red_contributed,
                total_red_in_stack=g.total_red_in_stack,
                threshold_met=g.threshold_met,
                wiped_out=g.wiped_out,
                risk_roll=g.risk_roll,
                risk_pct=g.risk_pct,
                earnings=p.period_earnings,
            ))
        r1 = player.in_round(1)
        total = sum(p.period_earnings for p in player.in_all_rounds())
        return dict(
            period_data=rows,
            total_earnings=total,
            lottery1=r1.lottery1,
            lottery2=r1.lottery2,
        )


page_sequence = [
    EnterName,
    Lottery1,
    Lottery2,
    Introduction,
    PhaseChange,
    Decision,
    ResultsWaitPage,
    RiskReveal,
    Results,
    Survey,
    FinalResults,
]
