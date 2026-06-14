import pygame
import os

#  ASSET LOADER  — cached; graceful placeholder on failure
class AssetLoader:
    _cache: dict = {}

    @staticmethod
    def image(path: str, size: tuple = None) -> pygame.Surface:
        key = (path, size)
        if key in AssetLoader._cache:
            return AssetLoader._cache[key]
        try:
            img = pygame.image.load(path).convert_alpha()
            if size:
                img = pygame.transform.smoothscale(img, size)
        except Exception as e:
            print(f"[AssetLoader] {os.path.basename(path)}: {e}")
            w, h = size or (80, 100)
            img  = pygame.Surface((w, h), pygame.SRCALPHA)
            img.fill((180, 0, 200, 180))
        AssetLoader._cache[key] = img
        return img

    @staticmethod
    def font(size: int, bold: bool = False) -> pygame.font.Font:
        try:
            return pygame.font.SysFont("arial", size, bold=bold)
        except Exception:
            return pygame.font.Font(None, size)
