"""Table felt and dealer button rendering."""

from __future__ import annotations

import pygame
from simulator.gui.colors import (
    FELT_GREEN, FELT_BORDER, TABLE_OUTLINE,
    DEALER_BTN, DEALER_BTN_TEXT, TEXT_WHITE, TEXT_MUTED,
)

# Dealer button colors
DEALER_YELLOW = (255, 215, 50)
DEALER_SHADOW = (60, 55, 20)
DEALER_BORDER = (180, 160, 30)

# Blind chip colors
SB_COLOR = (100, 160, 220)
BB_COLOR = (220, 120, 60)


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
    """Draw the dealer button as a prominent yellow puck."""
    radius = 16

    # Shadow
    pygame.draw.circle(surface, DEALER_SHADOW, (x + 2, y + 2), radius)

    # Main button (yellow)
    pygame.draw.circle(surface, DEALER_YELLOW, (x, y), radius)

    # Border ring
    pygame.draw.circle(surface, DEALER_BORDER, (x, y), radius, 2)

    # Inner ring
    pygame.draw.circle(surface, (255, 235, 100), (x, y), radius - 4, 1)

    # "D" text
    font = pygame.font.SysFont("arial", 15, bold=True)
    text = font.render("D", True, (40, 35, 10))
    rect = text.get_rect(center=(x, y))
    surface.blit(text, rect)


def draw_blind_chip(
    surface: pygame.Surface,
    x: int, y: int,
    label: str,
    color: tuple[int, int, int],
) -> None:
    """Draw a small blind/big blind chip indicator."""
    radius = 12

    # Chip
    pygame.draw.circle(surface, color, (x, y), radius)
    pygame.draw.circle(surface, (255, 255, 255), (x, y), radius, 1)

    # Label
    font = pygame.font.SysFont("arial", 10, bold=True)
    text = font.render(label, True, TEXT_WHITE)
    rect = text.get_rect(center=(x, y))
    surface.blit(text, rect)
