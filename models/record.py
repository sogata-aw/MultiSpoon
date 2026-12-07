import bisect

from pydantic import BaseModel


class Record(BaseModel):
    scores: list[int]

    def add_score(self, new_score: int):
        bisect.insort(self.scores, new_score)
        self.scores = self.scores[:5]
