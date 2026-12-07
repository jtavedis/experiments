import re

from otree.api import Bot, Submission, expect

from . import *


# How many red cards each bot plays, by round. 'one' = every student plays 1 red, so
# the stack holds exactly N red cards (= the threshold). 'short' = one student fewer.
PLAN = {
    1: 'all2', 2: 'all0', 3: 'one', 4: 'all1',
    5: 'all2', 6: 'all0', 7: 'short', 8: 'one',
    9: 'one', 10: 'all0', 11: 'short', 12: 'all2',
}


def my_red(plan, id_in_group):
    if plan == 'all2':
        return 2
    if plan == 'all0':
        return 0
    if plan == 'short':
        return 0 if id_in_group == 1 else 1
    return 1


def total_red(plan, n):
    return sum(my_red(plan, i) for i in range(1, n + 1))


def expected_risk(rn):
    return 0 if rn <= 4 else (20 if rn <= 8 else 80)


def check_results_page(html, rn, n, red):
    """Check the Results page the student sees for this round."""
    m = re.search(r'Total red in stack</div>\s*<div class="fw-bold fs-5">(\d+)</div>', html)
    total = int(m.group(1))
    earned = int(re.search(r'Earnings this round: <strong>\$(\d+)</strong>', html).group(1))
    formula = 6 * (2 - red) + total
    if rn <= 4 or total >= n:
        expect(earned, formula)
        expect('Wipeout' in html, False)
    else:
        expect(earned, 0 if 'Wipeout!' in html else formula)
    return total


class PlayerBot(Bot):
    def play_round(self):
        rn = self.round_number
        p = self.player
        n = len(self.group.get_players())
        expect(self.group.threshold, n)
        expect(self.group.risk_pct, expected_risk(rn))
        if rn == 1:
            yield EnterName, dict(name_entry=f'Bot{p.id_in_group}')
            yield Lottery1, dict(lottery1=2)
            yield Lottery2, dict(lottery2=3)
            # Instructor hold: no Next button, the instructor advances the class.
            expect('otree-btn-next' not in self.html, True)
            expect(f'<strong>{C.NUM_ROUNDS} rounds</strong>' in self.html, True)
            yield Submission(Introduction, check_html=False)
        if rn in (5, 9):
            expect('otree-btn-next' not in self.html, True)
            expect(f'{expected_risk(rn)}% risk' in self.html, True)
            expect(f'<strong>{n}</strong>' in self.html, True)   # threshold shown = class size
            yield Submission(PhaseChange, check_html=False)
        plan = PLAN[rn]
        yield Decision, dict(red_contributed=my_red(plan, p.id_in_group))
        if rn > 4 and total_red(plan, n) < n:
            expect(f'short of the <strong>{n}</strong> needed' in self.html, True)
            yield RiskReveal
        expect(check_results_page(self.html, rn, n, my_red(plan, p.id_in_group)), total_red(plan, n))
        if rn > 4 and total_red(plan, n) >= n:
            expect('Threshold reached' in self.html, True)
        yield Results
        if rn == C.NUM_ROUNDS:
            yield Survey, dict(survey_a=4, survey_b=3, survey_c=2, survey_d=4, survey_comment='')
            yield Submission(FinalResults, check_html=False)
