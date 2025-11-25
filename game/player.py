from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple

import pygame


DEFAULT_KEYMAP: Dict[str, int] = {
    "up": pygame.K_w,
    "down": pygame.K_s,
    "left": pygame.K_a,
    "right": pygame.K_d,
    "fire": pygame.K_SPACE,
    "activate": pygame.K_LSHIFT,
    "pause": pygame.K_p,
    "menu": pygame.K_ESCAPE,
}


ALTERNATE_KEYMAP: Dict[str, int] = {
    "up": pygame.K_UP,
    "down": pygame.K_DOWN,
    "left": pygame.K_LEFT,
    "right": pygame.K_RIGHT,
    "fire": pygame.K_KP0,
    "activate": pygame.K_RCTRL,
    "pause": pygame.K_RETURN,
    "menu": pygame.K_ESCAPE,
}


POWERUP_DURATIONS = {
    "rapid": 10.0,
    "shield": 5.0,
    "multi": 15.0,
}


@dataclass
class Projectile:
    position: pygame.Vector2
    velocity: pygame.Vector2
    color: Tuple[int, int, int]
    radius: float = 4.0
    ttl: float = 1.6
    damage: int = 1
    source: str = "player"


class Player:
    def __init__(self, position: Tuple[float, float], palette: Dict[str, Tuple[int, int, int]]):
        self.position = pygame.Vector2(position)
        self.velocity = pygame.Vector2()
        self.radius = 26
        self.acceleration = 520
        self.max_speed = 360
        self.friction = 0.90
        self.cooldown = 0.25
        self.last_shot_time = 0.0
        self.ammo = 40
        self.max_ammo = 40
        self.ammo_recharge_rate = 14  # per second
        self.aim_vector = pygame.Vector2(0, -1)
        self.palette = palette
        self.surface = self._build_surface()
        self.flash_timer = 0.0
        self.flash_duration = 0.08
        self.active_powerups: Dict[str, float] = {key: 0.0 for key in POWERUP_DURATIONS}
        self.power_queue: List[str] = []

    def _build_surface(self) -> pygame.Surface:
        surf = pygame.Surface((56, 64), pygame.SRCALPHA)
        ship_color = self.palette.get("player", (80, 200, 255))
        accent = self.palette.get("accent", (255, 255, 255))
        pygame.draw.polygon(
            surf,
            ship_color,
            [(28, 2), (54, 60), (28, 50), (2, 60)],
        )
        pygame.draw.polygon(
            surf,
            accent,
            [(28, 10), (46, 56), (28, 46), (10, 56)],
            width=2,
        )
        pygame.draw.circle(surf, accent, (28, 30), 6)
        return surf

    def set_palette(self, palette: Dict[str, Tuple[int, int, int]]):
        self.palette = palette
        self.surface = self._build_surface()

    def handle_movement(self, pressed: pygame.key.ScancodeWrapper, keymap: Dict[str, int], dt: float):
        direction = pygame.Vector2()
        if pressed[keymap["up"]]:
            direction.y -= 1
        if pressed[keymap["down"]]:
            direction.y += 1
        if pressed[keymap["left"]]:
            direction.x -= 1
        if pressed[keymap["right"]]:
            direction.x += 1
        if direction.length_squared() > 0:
            direction = direction.normalize()
            self.aim_vector = direction
        self.velocity += direction * self.acceleration * dt

    def update(self, dt: float, screen_rect: pygame.Rect):
        if self.velocity.length() > self.max_speed:
            self.velocity.scale_to_length(self.max_speed)
        self.position += self.velocity * dt
        self.velocity *= self.friction
        self.ammo = min(self.max_ammo, self.ammo + self.ammo_recharge_rate * dt)
        self.flash_timer = max(0.0, self.flash_timer - dt)
        for key in self.active_powerups:
            if self.active_powerups[key] > 0:
                self.active_powerups[key] = max(0.0, self.active_powerups[key] - dt)
        self._wrap_position(screen_rect)

    def _wrap_position(self, rect: pygame.Rect):
        if self.position.x < 0:
            self.position.x = rect.width
        elif self.position.x > rect.width:
            self.position.x = 0
        if self.position.y < 0:
            self.position.y = rect.height
        elif self.position.y > rect.height:
            self.position.y = 0

    def can_fire(self, now: float) -> bool:
        cd = self.cooldown * (0.45 if self.active_powerups["rapid"] > 0 else 1.0)
        return (now - self.last_shot_time) >= cd and self.ammo >= 1

    def fire(self, now: float) -> List[Projectile]:
        if not self.can_fire(now):
            return []
        self.last_shot_time = now
        self.ammo -= 1
        self.flash_timer = self.flash_duration
        angle_offsets = [0.0]
        if self.active_powerups["multi"] > 0:
            angle_offsets = [-0.25, 0.0, 0.25]
        projectiles: List[Projectile] = []
        base_direction = self.aim_vector.normalize() if self.aim_vector.length() else pygame.Vector2(0, -1)
        for offset in angle_offsets:
            direction = base_direction.rotate_rad(offset)
            velocity = direction * 700
            proj = Projectile(
                position=self.position + direction * (self.radius + 4),
                velocity=velocity,
                color=self.palette.get("projectile", (255, 230, 120)),
            )
            projectiles.append(proj)
        return projectiles

    def draw(self, surface: pygame.Surface):
        angle = -self.aim_vector.angle_to(pygame.Vector2(0, -1)) if self.aim_vector.length_squared() else 0
        rotated = pygame.transform.rotate(self.surface, angle)
        rect = rotated.get_rect(center=self.position)
        surface.blit(rotated, rect)
        if self.shield_active:
            pygame.draw.circle(
                surface,
                self.palette.get("powerup_shield", (120, 255, 200)),
                self.position,
                self.radius + 8,
                width=3,
            )
        if self.flash_timer > 0:
            radius = self.radius + 6
            alpha = int(255 * (self.flash_timer / self.flash_duration))
            flash = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
            pygame.draw.circle(
                flash,
                (*self.palette.get("flash", (255, 255, 255)), alpha),
                (radius, radius),
                radius,
            )
            surface.blit(flash, flash.get_rect(center=self.position))

    def queue_powerup(self, kind: str):
        self.power_queue.append(kind)

    def activate_queued_powerup(self):
        if not self.power_queue:
            return None
        kind = self.power_queue.pop(0)
        self.active_powerups[kind] = POWERUP_DURATIONS[kind]
        return kind

    @property
    def shield_active(self) -> bool:
        return self.active_powerups["shield"] > 0

    def reset(self, position: Tuple[float, float]):
        self.position.update(position)
        self.velocity.update(0, 0)
        self.ammo = self.max_ammo
        for key in self.active_powerups:
            self.active_powerups[key] = 0.0
        self.power_queue.clear()
        self.aim_vector.update(0, -1)
