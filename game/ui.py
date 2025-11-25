from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple

import pygame


PALETTES = {
    "default": {
        "background": (8, 10, 24),
        "stars": (120, 150, 255),
        "player": (70, 210, 255),
        "accent": (255, 255, 255),
        "projectile": (255, 220, 120),
        "asteroid": (140, 120, 90),
        "asteroid_accent": (210, 180, 150),
        "enemy": (255, 140, 140),
        "enemy_core": (255, 255, 255),
        "boss": (255, 200, 150),
        "powerup_rapid": (80, 200, 255),
        "powerup_shield": (120, 255, 200),
        "powerup_multi": (255, 150, 220),
        "text": (235, 235, 235),
    },
    "high_contrast": {
        "background": (0, 0, 0),
        "stars": (255, 255, 255),
        "player": (0, 255, 255),
        "accent": (255, 255, 255),
        "projectile": (255, 255, 0),
        "asteroid": (255, 128, 0),
        "asteroid_accent": (255, 200, 0),
        "enemy": (255, 0, 0),
        "enemy_core": (255, 255, 255),
        "boss": (255, 255, 255),
        "powerup_rapid": (0, 128, 255),
        "powerup_shield": (0, 255, 0),
        "powerup_multi": (255, 0, 255),
        "text": (255, 255, 255),
    },
}


COLORBLIND_FILTERS = {
    "none": (1.0, 1.0, 1.0),
    "protanopia": (1.0, 0.8, 0.8),
    "deuteranopia": (0.8, 1.0, 0.8),
    "tritanopia": (0.8, 0.8, 1.0),
}


def apply_color_filter(color: Tuple[int, int, int], filter_name: str) -> Tuple[int, int, int]:
    r, g, b = color
    fr, fg, fb = COLORBLIND_FILTERS.get(filter_name, (1.0, 1.0, 1.0))
    return (int(r * fr), int(g * fg), int(b * fb))


def build_palette(high_contrast: bool, colorblind_mode: str) -> Dict[str, Tuple[int, int, int]]:
    base = PALETTES["high_contrast" if high_contrast else "default"].copy()
    return {key: apply_color_filter(value, colorblind_mode) for key, value in base.items()}


UI_SIZES = {
    "small": 18,
    "medium": 24,
    "large": 32,
}


@dataclass
class SettingsEntry:
    label: str
    key: str
    kind: str  # info, control, slider, toggle, action, heading


@dataclass
class SettingsState:
    visible: bool = False
    selected_index: int = 0
    rebinding_key: str | None = None
    entries: List[SettingsEntry] = field(default_factory=list)

    def ensure_entries(self):
        if self.entries:
            return
        self.entries = [
            SettingsEntry("Controls", "heading_controls", "heading"),
            SettingsEntry("Move Up", "up", "control"),
            SettingsEntry("Move Down", "down", "control"),
            SettingsEntry("Move Left", "left", "control"),
            SettingsEntry("Move Right", "right", "control"),
            SettingsEntry("Fire", "fire", "control"),
            SettingsEntry("Activate Power-Up", "activate", "control"),
            SettingsEntry("Pause", "pause", "control"),
            SettingsEntry("Menu", "menu", "control"),
            SettingsEntry("Audio", "heading_audio", "heading"),
            SettingsEntry("Music Volume", "music_volume", "slider"),
            SettingsEntry("SFX Volume", "sfx_volume", "slider"),
            SettingsEntry("Music Mute", "music_mute", "toggle"),
            SettingsEntry("SFX Mute", "sfx_mute", "toggle"),
            SettingsEntry("Display", "heading_display", "heading"),
            SettingsEntry("UI Scale", "ui_scale", "cycle"),
            SettingsEntry("High Contrast", "high_contrast", "toggle"),
            SettingsEntry("Colorblind Mode", "colorblind", "cycle"),
            SettingsEntry("Reset Defaults", "reset", "action"),
        ]


class HUD:
    def __init__(self, ui_scale: str = "medium"):
        self.set_scale(ui_scale)

    def set_scale(self, ui_scale: str):
        base = UI_SIZES.get(ui_scale, UI_SIZES["medium"])
        self.font = pygame.font.SysFont("consolas", base)
        self.title_font = pygame.font.SysFont("consolas", base + 6, bold=True)

    def draw(self, surface: pygame.Surface, stats: Dict[str, int | float | str], palette: Dict[str, Tuple[int, int, int]]):
        text_color = palette.get("text", (235, 235, 235))
        score = self.font.render(f"Score: {stats['score']:,}", True, text_color)
        lives = self.font.render(f"Lives: {stats['lives']}", True, text_color)
        wave = self.font.render(f"Wave: {stats['wave']}", True, text_color)
        ammo = self.font.render(f"Ammo: {int(stats['ammo'])}", True, text_color)
        surface.blit(score, (24, 20))
        surface.blit(lives, (24, 20 + score.get_height()))
        surface.blit(wave, (surface.get_width() - wave.get_width() - 24, 20))
        surface.blit(ammo, (surface.get_width() - ammo.get_width() - 24, 20 + wave.get_height()))
        if stats.get("power_queue"):
            queue_text = ", ".join(name.title() for name in stats["power_queue"])
            queue = self.font.render(f"Power Queue: {queue_text}", True, text_color)
            surface.blit(queue, (24, surface.get_height() - queue.get_height() - 20))


class OverlayRenderer:
    def __init__(self):
        self.panel_surface: pygame.Surface | None = None

    def draw_pause(self, surface: pygame.Surface, font: pygame.font.Font):
        overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        surface.blit(overlay, (0, 0))
        text = font.render("Paused", True, (255, 255, 255))
        rect = text.get_rect(center=(surface.get_width() // 2, surface.get_height() // 2))
        surface.blit(text, rect)

    def draw_message(self, surface: pygame.Surface, font: pygame.font.Font, title: str, lines: List[str]):
        overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 180))
        surface.blit(overlay, (0, 0))
        title_surf = font.render(title, True, (255, 255, 255))
        surface.blit(title_surf, title_surf.get_rect(center=(surface.get_width() // 2, surface.get_height() // 2 - 80)))
        body_font = pygame.font.SysFont("consolas", font.get_height() - 6)
        for index, line in enumerate(lines):
            text = body_font.render(line, True, (220, 220, 220))
            surface.blit(text, text.get_rect(center=(surface.get_width() // 2, surface.get_height() // 2 - 30 + index * 28)))

    def draw_settings(
        self,
        surface: pygame.Surface,
        hud_font: pygame.font.Font,
        state: SettingsState,
        keymap: Dict[str, int],
        volumes: Dict[str, float],
        mutes: Dict[str, bool],
        display: Dict[str, str | bool],
    ):
        state.ensure_entries()
        panel = pygame.Surface((surface.get_width() * 0.8, surface.get_height() * 0.8), pygame.SRCALPHA)
        panel.fill((8, 8, 12, 230))
        panel_rect = panel.get_rect(center=(surface.get_width() // 2, surface.get_height() // 2))
        surface.blit(panel, panel_rect)
        body_font = pygame.font.SysFont("consolas", hud_font.get_height())
        heading_font = pygame.font.SysFont("consolas", hud_font.get_height() + 4, bold=True)
        y = panel_rect.top + 40
        for idx, entry in enumerate(state.entries):
            is_selected = idx == state.selected_index
            font = heading_font if entry.kind == "heading" else body_font
            color = (255, 220, 160) if is_selected else (220, 220, 220)
            text = entry.label
            value = ""
            if entry.kind == "control":
                key_name = pygame.key.name(keymap[entry.key])
                if state.rebinding_key == entry.key:
                    value = "<press key>"
                    color = (120, 200, 255)
                else:
                    value = key_name
            elif entry.key == "music_volume":
                value = f"{int(volumes['music'] * 100)}%"
            elif entry.key == "sfx_volume":
                value = f"{int(volumes['sfx'] * 100)}%"
            elif entry.key == "music_mute":
                value = "On" if mutes.get("music") else "Off"
            elif entry.key == "sfx_mute":
                value = "On" if mutes.get("sfx") else "Off"
            elif entry.key == "ui_scale":
                value = display.get("ui_scale", "medium").title()
            elif entry.key == "high_contrast":
                value = "On" if display.get("high_contrast") else "Off"
            elif entry.key == "colorblind":
                value = display.get("colorblind", "none").title()
            label_surface = font.render(text, True, color)
            surface.blit(label_surface, (panel_rect.left + 40, y))
            if value:
                value_surface = font.render(value, True, color)
                surface.blit(value_surface, (panel_rect.right - value_surface.get_width() - 40, y))
            y += label_surface.get_height() + 12
