"""Table felt and dealer button rendering."""

from __future__ import annotations

import pygame
from simulator.gui.colors import FELT_GREEN, FELT_BORDER, TABLE_OUTLINE, DEALER_BTN, DEALER_BTN_TEXT


def draw_table(
    surface: pygame.Surface,
    cx: int, cy: int,
    rx: int, ry: int,
) -> None:
    """Draw the green felt poker table."""
    # Outer border
    pygame.draw.ellipse(
        surface, TABLE_OUTLINE,
        (cx - rx - 6, cy - ry - 6, (rx + 6) * 2, (ry + 6) * 2),
    )
    # Felt border
    pygame.draw.ellipse(
        surface, FELT_BORDER,
        (cx - rx - 3, cy - ry - 3, (rx + 3) * 2, (ry + 3) * 2),
    )
    # Felt
    pygame.draw.ellipse(
        surface, FELT_GREEN,
        (cx - rx, cy - ry, rx * 2, ry * 2),
    )


def draw_dealer_button(
    surface: pygame.Surface,
    x: int, y: int,
) -> None:
    """Draw the dealer button."""
    pygame.draw.circle(surface, DEALER_BTN, (x, y), 14)
    font = pygame.font.SysFont("arial", 12, bold=True)
    text = font.render("D", True, DEALER_BTN_TEXT)
    rect = text.get_rect(center=(x, y))
    surface.blit(text, rect)
