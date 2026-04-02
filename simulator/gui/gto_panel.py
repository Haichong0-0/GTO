"""GTO overlay panel: toggleable right-side analysis display."""

from __future__ import annotations

import pygame
from gto.core.card import int_to_str
from simulator.overlay.gto_advisor import GTOAnalysis
from simulator.gui.colors import (
    GTO_PANEL_BG, GTO_PANEL_BORDER, GTO_BAR_FILL, GTO_BAR_BG,
    GTO_HIGHLIGHT, TEXT_WHITE, TEXT_LIGHT, TEXT_MUTED, TEXT_GOLD,
)


class GTOPanel:
    """Renders the GTO analysis overlay panel."""

    def __init__(self):
        self.visible = False

    def toggle(self) -> None:
        self.visible = not self.visible

    def draw(
        self,
        surface: pygame.Surface,
        panel_rect: pygame.Rect,
        analysis: GTOAnalysis | None,
        hole_cards: list[int] | None = None,
    ) -> None:
        """Draw the GTO panel."""
        if not self.visible:
            return

        # Background
        pygame.draw.rect(surface, GTO_PANEL_BG, panel_rect)
        pygame.draw.rect(surface, GTO_PANEL_BORDER, panel_rect, 2)

        x = panel_rect.left + 15
        y = panel_rect.top + 15
        w = panel_rect.width - 30

        # Title
        title_font = pygame.font.SysFont("arial", 16, bold=True)
        title = title_font.render("GTO ADVISOR", True, TEXT_GOLD)
        surface.blit(title, (x, y))
        y += 30

        if analysis is None:
            msg_font = pygame.font.SysFont("arial", 12)
            msg = msg_font.render("Waiting for your turn...", True, TEXT_MUTED)
            surface.blit(msg, (x, y))
            return

        font = pygame.font.SysFont("arial", 13)
        font_bold = pygame.font.SysFont("arial", 13, bold=True)
        font_small = pygame.font.SysFont("arial", 11)

        # Your hand
        if hole_cards:
            label = font.render("Your Hand:", True, TEXT_LIGHT)
            surface.blit(label, (x, y))
            cards_str = " ".join(int_to_str(c) for c in hole_cards)
            cards_surf = font_bold.render(cards_str, True, TEXT_WHITE)
            surface.blit(cards_surf, (x + 80, y))
            y += 22

        # Hand class
        label = font.render("Hand Class:", True, TEXT_LIGHT)
        surface.blit(label, (x, y))
        hc_surf = font_bold.render(analysis.hand_class, True, TEXT_WHITE)
        surface.blit(hc_surf, (x + 90, y))
        y += 28

        # EHS
        label = font.render("EHS:", True, TEXT_LIGHT)
        surface.blit(label, (x, y))
        ehs_pct = f"{analysis.ehs:.0%}"
        ehs_surf = font_bold.render(ehs_pct, True, TEXT_WHITE)
        surface.blit(ehs_surf, (x + 40, y))
        y += 20

        # EHS bar
        bar_h = 14
        pygame.draw.rect(surface, GTO_BAR_BG, (x, y, w, bar_h), border_radius=3)
        fill_w = int(w * analysis.ehs)
        if fill_w > 0:
            pygame.draw.rect(surface, GTO_BAR_FILL, (x, y, fill_w, bar_h), border_radius=3)
        y += bar_h + 10

        # Bucket
        label = font.render(f"Bucket: {analysis.bucket}", True, TEXT_LIGHT)
        surface.blit(label, (x, y))
        y += 28

        # Separator
        pygame.draw.line(surface, GTO_PANEL_BORDER, (x, y), (x + w, y))
        y += 10

        # Action probabilities
        if analysis.has_trained_strategy and analysis.action_probabilities:
            header = font_bold.render("Action Probabilities", True, TEXT_WHITE)
            surface.blit(header, (x, y))
            y += 22

            # Sort by probability descending
            sorted_actions = sorted(
                analysis.action_probabilities.items(),
                key=lambda kv: kv[1],
                reverse=True,
            )

            for action_name, prob in sorted_actions:
                is_recommended = (action_name == analysis.recommended_action)

                # Highlight recommended
                if is_recommended:
                    highlight_rect = pygame.Rect(x - 5, y - 2, w + 10, 24)
                    pygame.draw.rect(surface, (60, 80, 50), highlight_rect, border_radius=4)
                    marker = font_bold.render(">", True, GTO_HIGHLIGHT)
                    surface.blit(marker, (x - 2, y))

                # Action name
                name_color = GTO_HIGHLIGHT if is_recommended else TEXT_LIGHT
                name_surf = font.render(action_name.upper(), True, name_color)
                surface.blit(name_surf, (x + 12, y))

                # Probability text
                prob_str = f"{prob:.0%}"
                prob_surf = font_bold.render(prob_str, True, TEXT_WHITE)
                surface.blit(prob_surf, (x + w - 40, y))

                y += 18

                # Probability bar
                bar_h2 = 8
                pygame.draw.rect(surface, GTO_BAR_BG, (x + 12, y, w - 55, bar_h2), border_radius=2)
                bar_fill = int((w - 55) * prob)
                if bar_fill > 0:
                    bar_color = GTO_HIGHLIGHT if is_recommended else GTO_BAR_FILL
                    pygame.draw.rect(surface, bar_color, (x + 12, y, bar_fill, bar_h2), border_radius=2)
                y += bar_h2 + 8

            y += 5
            # Recommended action
            if analysis.recommended_action:
                rec_label = font.render("Recommended:", True, TEXT_LIGHT)
                surface.blit(rec_label, (x, y))
                rec_val = font_bold.render(analysis.recommended_action.upper(), True, GTO_HIGHLIGHT)
                surface.blit(rec_val, (x + 100, y))
        else:
            no_strat = font_small.render("No strategy file loaded.", True, TEXT_MUTED)
            surface.blit(no_strat, (x, y))
            y += 16
            no_strat2 = font_small.render("Showing EHS only.", True, TEXT_MUTED)
            surface.blit(no_strat2, (x, y))

        # Toggle hint at bottom
        hint_font = pygame.font.SysFont("arial", 10)
        hint = hint_font.render("Press G to toggle this panel", True, TEXT_MUTED)
        hint_rect = hint.get_rect(centerx=panel_rect.centerx, bottom=panel_rect.bottom - 10)
        surface.blit(hint, hint_rect)
