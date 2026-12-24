#Sequential probability ratio test: decides whether engine a is stronger than b while the match is still running,
#so a clear result stops early and only a close one uses every game.
#It compares two guesses about the Elo difference, elo0 ("no real gain") and elo1 ("a gain worth having").
#Games are counted in pairs, the same opening with both colours, because the two games of a pair are not independent.
import math

ERROR = 0.05 #chance of a wrong verdict when the true difference is exactly elo0 or elo1
MIN_PAIRS = 10 #the formula assumes many pairs, so the first few never decide


'''
Engine a's average score in every finished pair of games: 0, 0.25, 0.5, 0.75 or 1
'''
def pair_scores(records):
    points = [0.5 if record.result == "1/2-1/2" else float((record.result == "1-0") == (game % 2 == 0))
              for game, record in enumerate(records)]
    return [(points[i] + points[i + 1]) / 2 for i in range(0, len(points) - 1, 2)]


def expected_score(elo):
    return 1 / (1 + 10 ** (-elo / 400))


class Sprt:
    def __init__(self, elo0, elo1):
        self.score0, self.score1 = expected_score(elo0), expected_score(elo1)
        self.bound = math.log((1 - ERROR) / ERROR)

    '''
    Log of how much likelier the results are under elo1 than under elo0 (normal approximation)
    '''
    def ratio(self, scores):
        if not scores:
            return 0.0
        #one extra level pair split over win and loss keeps the spread above zero
        count = len(scores) + 1
        mean = (sum(scores) + 0.5) / count
        spread = (sum(score * score for score in scores) + 0.5) / count - mean * mean
        return count * (self.score1 - self.score0) * (2 * mean - self.score0 - self.score1) / (2 * spread)

    def verdict(self, scores):
        if len(scores) < MIN_PAIRS:
            return None
        ratio = self.ratio(scores)
        if ratio >= self.bound:
            return "stronger"
        if ratio <= -self.bound:
            return "not stronger"
        return None
