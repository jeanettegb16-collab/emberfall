import os
import unittest
from unittest.mock import Mock, patch

import pygame as pg

from game_sprites import ANCHOR, knight, knight_pose
from hud import Fonts
from main import Game


class GameSpriteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.display.init()
        pg.font.init()
        pg.display.set_mode((1280, 720))

    def test_weapon_and_silhouette_changes(self):
        poses = [('stride','blade'),('plant','blade'),('dodge','blade'),
                 ('blade_cut','blade'),('hammer_hit','hammer'),('lance_hit','lance'),('dead','blade')]
        frames = [knight(p,w,1) for p,w in poses]
        self.assertEqual(len({pg.image.tobytes(s,'RGBA') for s in frames}),len(poses))
        self.assertEqual(frames[0].get_bounding_rect().bottom,(ANCHOR[1]+1)*2)
        self.assertIs(knight(*poses[0],1),frames[0])

    def test_phase_observation_does_not_mutate_attack_or_collision(self):
        game=Game(Mock(vol_music=.6,vol_sfx=.8),Fonts())
        game.new_game()
        p=game.player
        p.on_ground=True
        p.weapon_idx=1
        p.start_attack('heavy')
        self.assertEqual(knight_pose(p,0),'hammer_draw')
        p.atk.update(phase='active',t=.01)
        self.assertEqual(knight_pose(p,0),'hammer_hit')
        before=(dict(p.atk),p.rect(),p.hurtbox(),p.stamina)
        with patch.dict(os.environ,EMBERFALL_RENDERER='pixel'):
            game.render(pg.display.get_surface())
        self.assertEqual(before,(p.atk,p.rect(),p.hurtbox(),p.stamina))
