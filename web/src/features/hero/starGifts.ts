const SLOTS_PER_RANK = 5
export const MAX_HERO_RANK = 12
export const MAX_STAR_GIFTS = MAX_HERO_RANK * SLOTS_PER_RANK
export const RANK_STAR_GIFT_POSITIONS = [1, 2, 3, 4, 5]

export function starGiftRankSlots(rank: number) {
  return RANK_STAR_GIFT_POSITIONS.map(position => (rank - 1) * SLOTS_PER_RANK + position)
}

export function starGiftCount(rank: number, positions: number[]) {
  return (rank - 1) * SLOTS_PER_RANK + positions.length
}
