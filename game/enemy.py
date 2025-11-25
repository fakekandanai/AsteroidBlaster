from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import List, Tuple

import pygame


ASTEROID_STATS = {
    "large": {"radius": 46, "speed": (60, 120), "score": 25},
    "medium": {"radius": 30, "speed": (90, 150), "score": 15},
    "small": {"radius": 18, "speed": (140, 220), "score": 10},
}


POWERUP_TYPES = ("rapid", "shield", "multi")


@dataclass
class EnemyBullet:
    position: pygame.Vector2
    velocity: pygame.Vector2
    color: Tuple[int, int, int]
    ttl: float = 3.0
    radius: float = 5.0
    damage: int = 1
    source: str = "enemy"


class Asteroid:
    def __init__(self, position: Tuple[float, float], size: str = "large"):
        data = ASTEROID_STATS[size]
        self.position = pygame.Vector2(position)
        angle = random.uniform(0, math.tau)
        speed = random.uniform(*data["speed"])
        self.velocity = pygame.Vector2(math.cos(angle), math.sin(angle)) * speed
        self.rotation = random.uniform(0, 360)
        self.rotation_speed = random.uniform(-60, 60)
        self.size = size
        self.radius = data["radius"]
        self.score = data["score"]

    def update(self, dt: float, screen_rect: pygame.Rect):
        self.position += self.velocity * dt
        self.rotation = (self.rotation + self.rotation_speed * dt) % 360
        if self.position.x < -self.radius:
            self.position.x = screen_rect.width + self.radius
        elif self.position.x > screen_rect.width + self.radius:
            self.position.x = -self.radius
        if self.position.y < -self.radius:
            self.position.y = screen_rect.height + self.radius
        elif self.position.y > screen_rect.height + self.radius:
            self.position.y = -self.radius

    def draw(self, surface: pygame.Surface, palette):
        color = palette.get("asteroid", (150, 120, 90))
        pygame.draw.circle(surface, color, self.position, self.radius)
        accents = palette.get("asteroid_accent", (200, 180, 160))
        pygame.draw.circle(surface, accents, self.position, int(self.radius * 0.5), width=2)

    def split(self) -> List["Asteroid"]:
        if self.size == "large":
            return [Asteroid(self.position, "medium") for _ in range(2)]
        if self.size == "medium":
            return [Asteroid(self.position, "small") for _ in range(2)]
        return []


class EnemyShip:
    def __init__(self, position: Tuple[float, float]):
        self.position = pygame.Vector2(position)
        self.velocity = pygame.Vector2(random.choice([-1, 1]) * 160, random.uniform(-60, 60))
        self.radius = 24
        self.health = 3
        self.score = 50
        self.shoot_interval = random.uniform(1.2, 2.0)
        self.shoot_timer = 0.0

    def update(self, dt: float, player_pos: pygame.Vector2, screen_rect: pygame.Rect) -> List[EnemyBullet]:
        self.position += self.velocity * dt
        bullets: List[EnemyBullet] = []
        if self.position.x < -self.radius or self.position.x > screen_rect.width + self.radius:
            self.velocity.x *= -1
        if self.position.y < self.radius or self.position.y > screen_rect.height * 0.6:
            self.velocity.y *= -1
        self.shoot_timer += dt
        if self.shoot_timer >= self.shoot_interval:
            self.shoot_timer = 0.0
            direction = (player_pos - self.position)
            if direction.length_squared() == 0:
                direction = pygame.Vector2(0, 1)
            direction = direction.normalize() * 240
            bullets.append(
                EnemyBullet(
                    position=self.position.copy(),
                    velocity=direction,
                    color=(255, 90, 90),
                )
            )
        return bullets

    def draw(self, surface: pygame.Surface, palette):
        color = palette.get("enemy", (255, 120, 120))
        pygame.draw.polygon(
            surface,
            color,
            [
                (self.position.x - 30, self.position.y + 20),
                (self.position.x, self.position.y - 20),
                (self.position.x + 30, self.position.y + 20),
            ],
        )
        pygame.draw.circle(surface, palette.get("enemy_core", (255, 255, 255)), self.position, 6)


class BossAsteroid:
    def __init__(self, position: Tuple[float, float]):
        self.position = pygame.Vector2(position)
        self.health = 80
        self.radius = 80
        self.velocity = pygame.Vector2(0, 60)
        self.score = 500
        self.slam_timer = 0.0
        self.slam_interval = 4.0

    def update(self, dt: float, screen_rect: pygame.Rect) -> List[EnemyBullet]:
        bullets: List[EnemyBullet] = []
        self.position += self.velocity * dt
        if self.position.y < 150 or self.position.y > screen_rect.height - 120:
            self.velocity.y *= -1
        self.slam_timer += dt
        if self.slam_timer >= self.slam_interval:
            self.slam_timer = 0.0
            for angle in range(0, 360, 30):
                direction = pygame.Vector2(1, 0).rotate(angle) * 200
                bullets.append(
                    EnemyBullet(
                        position=self.position.copy(),
                        velocity=direction,
                        color=(255, 180, 80),
                        damage=2,
                    )
                )
        return bullets

    def draw(self, surface: pygame.Surface, palette):
        base = palette.get("boss", (255, 200, 120))
        pygame.draw.circle(surface, base, self.position, self.radius)
        pygame.draw.circle(surface, (0, 0, 0), self.position, int(self.radius * 0.6), width=3)


@dataclass
class PowerUpPickup:
    kind: str
    position: pygame.Vector2
    velocity: pygame.Vector2
    ttl: float = 9.0
    radius: int = 16

    def update(self, dt: float):
        self.position += self.velocity * dt
        self.ttl -= dt

    def draw(self, surface: pygame.Surface, palette):
        colors = {
            "rapid": palette.get("powerup_rapid", (120, 200, 255)),
            "shield": palette.get("powerup_shield", (120, 255, 180)),
            "multi": palette.get("powerup_multi", (255, 150, 220)),
        }
        pygame.draw.circle(surface, colors[self.kind], self.position, self.radius)
        pygame.draw.circle(surface, (255, 255, 255), self.position, self.radius, width=2)
