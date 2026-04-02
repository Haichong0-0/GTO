"""Dynamic layout calculations for N-player table."""

from __future__ import annotations

import math
import pygame


class Layout:
    """Computes positions for all GUI elements based on window size and player count."""

    def __init__(self, width: int, height: int, num_players: int, gto_panel_visible: bool = False):
        self.width = width
        self.height = height
        self.num_players = num_players
        self.gto_panel_width = 280 if gto_panel_visible else 0
        self.table_width = width - self.gto_panel_width

        # Table ellipse
        self.table_cx = self.table_width // 2
        self.table_cy = height // 2 - 30
        self.table_rx = int(self.table_width * 0.40)
        self.table_ry = int(height * 0.32)

        # Card dimensions
        self.card_w = 48
        self.card_h = 68
        self.card_gap = 6

        # Action panel
        self.action_panel_rect = pygame.Rect(20, height - 90, self.table_width - 40, 80)

    def seat_positions(self) -> list[tuple[int, int]]:
        """Get (x, y) center positions for each seat arranged on an ellipse.

        Seat 0 (human) is at the bottom center.
        """
        positions = []
        for i in range(self.num_players):
            # Start from bottom (270 degrees) and go clockwise
            angle = math.radians(90 + (360 / self.num_players) * i)
            x = self.table_cx + int(self.table_rx * 1.15 * math.cos(angle))
            y = self.table_cy + int(self.table_ry * 1.15 * math.sin(angle))
            positions.append((x, y))
        return positions

    def community_card_positions(self, num_cards: int) -> list[tuple[int, int]]:
        """Get top-left positions for community cards centered on the table."""
        total_w = num_cards * self.card_w + (num_cards - 1) * self.card_gap
        start_x = self.table_cx - total_w // 2
        y = self.table_cy - self.card_h // 2
        return [(start_x + i * (self.card_w + self.card_gap), y) for i in range(num_cards)]

    def pot_position(self) -> tuple[int, int]:
        """Center position for pot text."""
        return (self.table_cx, self.table_cy + self.card_h // 2 + 25)

    def gto_panel_rect(self) -> pygame.Rect:
        """Rectangle for the GTO overlay panel."""
        return pygame.Rect(self.table_width, 0, self.gto_panel_width, self.height)

    def dealer_button_pos(self, seat_pos: tuple[int, int]) -> tuple[int, int]:
        """Position for dealer button near a seat."""
        # Offset toward the table center
        dx = self.table_cx - seat_pos[0]
        dy = self.table_cy - seat_pos[1]
        dist = math.sqrt(dx * dx + dy * dy) or 1
        return (
            seat_pos[0] + int(dx / dist * 45),
            seat_pos[1] + int(dy / dist * 45),
        )

    def player_card_positions(self, seat_pos: tuple[int, int]) -> list[tuple[int, int]]:
        """Top-left positions for 2 hole cards near a seat."""
        x = seat_pos[0] - self.card_w - 2
        y = seat_pos[1] - self.card_h - 15
        return [(x, y), (x + self.card_w + 4, y)]
