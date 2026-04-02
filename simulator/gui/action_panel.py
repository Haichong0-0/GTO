"""Action panel: Fold/Check/Call/Bet/Raise buttons with bet slider."""

from __future__ import annotations

import pygame
from gto.game.action import Action, ActionType, FOLD, CHECK
from simulator.gui.colors import (
    BTN_FOLD, BTN_FOLD_HOVER, BTN_CHECK, BTN_CHECK_HOVER,
    BTN_BET, BTN_BET_HOVER, BTN_DISABLED, BTN_TEXT,
    SLIDER_BG, SLIDER_FILL, SLIDER_HANDLE, TEXT_WHITE, TEXT_LIGHT,
)


class ActionPanel:
    """Renders action buttons and bet slider for the human player."""

    def __init__(self):
        self.enabled = False
        self.legal_actions: list[Action] = []
        self.pot: int = 0
        self.player_chips: int = 0
        self.min_bet: int = 2
        self.max_bet: int = 100
        self.slider_value: float = 0.0  # 0.0 to 1.0
        self._dragging_slider = False
        self._buttons: list[tuple[pygame.Rect, str, Action | None]] = []
        self._slider_rect = pygame.Rect(0, 0, 0, 0)
        self._preset_buttons: list[tuple[pygame.Rect, str, float]] = []

    def update(self, legal_actions: list[Action], pot: int, player_chips: int, big_blind: int) -> None:
        """Update panel state with current legal actions."""
        self.legal_actions = legal_actions
        self.pot = pot
        self.player_chips = player_chips
        self.enabled = len(legal_actions) > 0

        # Determine bet range
        has_bet = any(a.type in (ActionType.BET, ActionType.RAISE) for a in legal_actions)
        if has_bet:
            for a in legal_actions:
                if a.type in (ActionType.BET, ActionType.RAISE):
                    self.min_bet = a.amount
                    break
            self.max_bet = player_chips
        else:
            self.min_bet = big_blind
            self.max_bet = player_chips

        self.slider_value = 0.0

    def _current_bet_amount(self) -> int:
        """Get current bet amount from slider position."""
        return int(self.min_bet + self.slider_value * (self.max_bet - self.min_bet))

    def handle_event(self, event: pygame.Event, panel_rect: pygame.Rect) -> Action | None:
        """Handle mouse events. Returns Action if the human commits."""
        if not self.enabled:
            return None

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            # Check button clicks
            for rect, label, action in self._buttons:
                if rect.collidepoint(event.pos) and action is not None:
                    if action.type in (ActionType.BET, ActionType.RAISE):
                        amount = self._current_bet_amount()
                        return Action(action.type, amount)
                    return action

            # Check preset buttons
            for rect, label, frac in self._preset_buttons:
                if rect.collidepoint(event.pos):
                    if frac >= 999:  # All-in
                        self.slider_value = 1.0
                    else:
                        target = int(self.pot * frac)
                        target = max(self.min_bet, min(target, self.max_bet))
                        if self.max_bet > self.min_bet:
                            self.slider_value = (target - self.min_bet) / (self.max_bet - self.min_bet)
                        else:
                            self.slider_value = 1.0
                    return None

            # Check slider
            if self._slider_rect.collidepoint(event.pos):
                self._dragging_slider = True
                self._update_slider_pos(event.pos[0])

        elif event.type == pygame.MOUSEBUTTONUP:
            self._dragging_slider = False

        elif event.type == pygame.MOUSEMOTION and self._dragging_slider:
            self._update_slider_pos(event.pos[0])

        return None

    def _update_slider_pos(self, mouse_x: int) -> None:
        left = self._slider_rect.left
        right = self._slider_rect.right
        self.slider_value = max(0.0, min(1.0, (mouse_x - left) / (right - left)))

    def draw(self, surface: pygame.Surface, panel_rect: pygame.Rect) -> None:
        """Draw the action panel."""
        self._buttons.clear()
        self._preset_buttons.clear()

        if not self.enabled:
            return

        x, y = panel_rect.left, panel_rect.top
        btn_w, btn_h = 110, 38
        gap = 10
        mouse_pos = pygame.mouse.get_pos()

        # Determine which action types are available
        has_fold = any(a.type == ActionType.FOLD for a in self.legal_actions)
        has_check = any(a.type == ActionType.CHECK for a in self.legal_actions)
        has_call = any(a.type == ActionType.CALL for a in self.legal_actions)
        has_bet = any(a.type in (ActionType.BET, ActionType.RAISE) for a in self.legal_actions)
        has_allin = any(a.type == ActionType.ALL_IN for a in self.legal_actions)

        call_amount = 0
        for a in self.legal_actions:
            if a.type == ActionType.CALL:
                call_amount = a.amount

        btn_x = x

        # Fold button
        if has_fold:
            rect = pygame.Rect(btn_x, y + 5, btn_w, btn_h)
            hover = rect.collidepoint(mouse_pos)
            color = BTN_FOLD_HOVER if hover else BTN_FOLD
            pygame.draw.rect(surface, color, rect, border_radius=6)
            font = pygame.font.SysFont("arial", 14, bold=True)
            text = font.render("FOLD", True, BTN_TEXT)
            surface.blit(text, text.get_rect(center=rect.center))
            self._buttons.append((rect, "FOLD", FOLD))
            btn_x += btn_w + gap

        # Check/Call button
        if has_check or has_call:
            rect = pygame.Rect(btn_x, y + 5, btn_w, btn_h)
            hover = rect.collidepoint(mouse_pos)
            color = BTN_CHECK_HOVER if hover else BTN_CHECK
            pygame.draw.rect(surface, color, rect, border_radius=6)
            font = pygame.font.SysFont("arial", 14, bold=True)
            if has_check:
                label = "CHECK"
                action = CHECK
            else:
                label = f"CALL ${call_amount}"
                action = Action(ActionType.CALL, call_amount)
            text = font.render(label, True, BTN_TEXT)
            surface.blit(text, text.get_rect(center=rect.center))
            self._buttons.append((rect, label, action))
            btn_x += btn_w + gap

        # Bet/Raise button
        if has_bet or has_allin:
            rect = pygame.Rect(btn_x, y + 5, btn_w, btn_h)
            hover = rect.collidepoint(mouse_pos)
            color = BTN_BET_HOVER if hover else BTN_BET
            pygame.draw.rect(surface, color, rect, border_radius=6)
            font = pygame.font.SysFont("arial", 14, bold=True)
            amount = self._current_bet_amount()
            bet_type = None
            for a in self.legal_actions:
                if a.type in (ActionType.BET, ActionType.RAISE):
                    bet_type = a.type
                    break
            if bet_type == ActionType.BET:
                label = f"BET ${amount}"
            elif bet_type == ActionType.RAISE:
                label = f"RAISE ${amount}"
            else:
                label = f"ALL-IN ${self.player_chips}"
                bet_type = ActionType.ALL_IN
            text = font.render(label, True, BTN_TEXT)
            surface.blit(text, text.get_rect(center=rect.center))
            if bet_type:
                self._buttons.append((rect, label, Action(bet_type, amount)))
            btn_x += btn_w + gap

        # Slider (only if bet/raise available)
        if has_bet:
            slider_x = btn_x + 10
            slider_w = panel_rect.right - slider_x - 20
            slider_y = y + 15
            slider_h = 16
            self._slider_rect = pygame.Rect(slider_x, slider_y, slider_w, slider_h)

            # Background
            pygame.draw.rect(surface, SLIDER_BG, self._slider_rect, border_radius=4)
            # Fill
            fill_w = int(slider_w * self.slider_value)
            if fill_w > 0:
                fill_rect = pygame.Rect(slider_x, slider_y, fill_w, slider_h)
                pygame.draw.rect(surface, SLIDER_FILL, fill_rect, border_radius=4)
            # Handle
            handle_x = slider_x + fill_w
            pygame.draw.circle(surface, SLIDER_HANDLE, (handle_x, slider_y + slider_h // 2), 10)

            # Amount label
            font_amt = pygame.font.SysFont("arial", 12)
            amt_text = f"${self._current_bet_amount():,}"
            amt_surf = font_amt.render(amt_text, True, TEXT_WHITE)
            surface.blit(amt_surf, (slider_x, slider_y + slider_h + 4))

            # Min/max labels
            min_surf = font_amt.render(f"${self.min_bet}", True, TEXT_LIGHT)
            max_surf = font_amt.render(f"${self.max_bet}", True, TEXT_LIGHT)
            surface.blit(min_surf, (slider_x, slider_y - 15))
            surface.blit(max_surf, max_surf.get_rect(right=slider_x + slider_w, top=slider_y - 15))

            # Preset buttons below slider
            presets = [("1/3", 0.33), ("1/2", 0.5), ("3/4", 0.75), ("Pot", 1.0), ("2x", 2.0), ("All-In", 999)]
            preset_w = (slider_w - (len(presets) - 1) * 4) // len(presets)
            preset_y = slider_y + slider_h + 22
            for i, (plabel, pfrac) in enumerate(presets):
                prect = pygame.Rect(slider_x + i * (preset_w + 4), preset_y, preset_w, 22)
                hover = prect.collidepoint(mouse_pos)
                color = BTN_BET_HOVER if hover else BTN_BET
                pygame.draw.rect(surface, color, prect, border_radius=4)
                pfont = pygame.font.SysFont("arial", 10, bold=True)
                psurf = pfont.render(plabel, True, BTN_TEXT)
                surface.blit(psurf, psurf.get_rect(center=prect.center))
                self._preset_buttons.append((prect, plabel, pfrac))
