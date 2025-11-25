from __future__ import annotations

import random
from dataclasses import dataclass
from typing import List, Tuple

import pygame


@dataclass
class Particle:
    position: pygame.Vector2
    velocity: pygame.Vector2
    life: float
    color: Tuple[int, int, int]
    radius: float


class ScreenFlash:
    def __init__(self):
        self.timer = 0.0
        self.duration = 0.0
        self.color = (255, 255, 255)

    def trigger(self, color: Tuple[int, int, int], duration: float = 0.25):
        self.color = color
        self.duration = duration
        self.timer = duration

    def apply(self, surface: pygame.Surface):
        if self.timer <= 0:
            return
        alpha = int(255 * (self.timer / self.duration))
        overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        overlay.fill((*self.color, alpha))
        surface.blit(overlay, (0, 0))

    def update(self, dt: float):
        self.timer = max(0.0, self.timer - dt)


class ScreenShake:
    def __init__(self):
        self.timer = 0.0
        self.duration = 0.0
        self.intensity = 0.0

    def trigger(self, intensity: float, duration: float = 0.4):
        self.intensity = intensity
        self.duration = duration
        self.timer = duration

    def offset(self) -> pygame.Vector2:
        if self.timer <= 0:
            return pygame.Vector2()
        factor = self.timer / self.duration
        return pygame.Vector2(
            random.uniform(-self.intensity, self.intensity) * factor,
            random.uniform(-self.intensity, self.intensity) * factor,
        )

    def update(self, dt: float):
        self.timer = max(0.0, self.timer - dt)


class EffectManager:
    def __init__(self):
        self.particles: List[Particle] = []
        self.flash = ScreenFlash()
        self.damage_flash = ScreenFlash()
        self.shake = ScreenShake()

    def spawn_explosion(self, position: pygame.Vector2, color: Tuple[int, int, int]):
        for _ in range(24):
            direction = pygame.Vector2(1, 0).rotate(random.uniform(0, 360))
            speed = random.uniform(80, 260)
            particle = Particle(
                position=position.copy(),
                velocity=direction * speed,
                life=random.uniform(0.4, 0.9),
                color=color,
                radius=random.uniform(2, 6),
            )
            self.particles.append(particle)

    def spawn_sparks(self, position: pygame.Vector2, color: Tuple[int, int, int]):
        for _ in range(12):
            vel = pygame.Vector2(random.uniform(-1, 1), random.uniform(-1, 1)) * random.uniform(120, 200)
            particle = Particle(position.copy(), vel, random.uniform(0.2, 0.4), color, 2)
            self.particles.append(particle)

    def trigger_hit_flash(self):
        self.flash.trigger((255, 255, 255), 0.18)

    def trigger_damage_flash(self):
        self.damage_flash.trigger((255, 40, 60), 0.35)
        self.flash.trigger((255, 255, 255), 0.12)
        self.shake.trigger(12, 0.4)

    def update(self, dt: float):
        for particle in list(self.particles):
            particle.position += particle.velocity * dt
            particle.life -= dt
            particle.radius = max(0.0, particle.radius - dt * 4)
            if particle.life <= 0 or particle.radius <= 0:
                self.particles.remove(particle)
        self.flash.update(dt)
        self.damage_flash.update(dt)
        self.shake.update(dt)

    def draw(self, surface: pygame.Surface):
        for particle in self.particles:
            alpha = int(255 * (particle.life))
            if alpha <= 0:
                continue
            radius = int(max(1, particle.radius))
            pygame.draw.circle(surface, particle.color, particle.position, radius)

    def apply_overlays(self, surface: pygame.Surface):
        self.flash.apply(surface)
        self.damage_flash.apply(surface)
