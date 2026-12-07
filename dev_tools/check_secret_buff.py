"""秘闻金币加成在低层开启、六层关闭的离线回归检查。"""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from module.exception import TaskEnd
from tasks.Component.GeneralBattle.general_battle import BattleBehaviorScope
from tasks.Component.GeneralBuff.config_buff import BuffClass
from tasks.Secret.config import Secret
from tasks.Secret.script_task import ScriptTask


class SecretBuffTests(unittest.TestCase):
    def owner(self):
        owner = object.__new__(ScriptTask)
        settings = Secret(secret_config={'secret_gold_50': True, 'secret_gold_100': True})
        owner.config = SimpleNamespace(secret=settings, model=SimpleNamespace(secret=settings))
        owner._battle_shared_state = {}
        owner.screenshot = Mock()
        owner.appear_then_click = Mock(return_value=False)
        owner._prepare_click_ready = Mock(return_value=False)
        owner.switch_preset_team = Mock()
        owner.check_and_open_buff = Mock()
        return owner

    def test_secret_scope_changes_only_buff(self):
        owner = self.owner()
        scopes = owner._get_battle_behavior_scopes(owner.battle_config, 'secret')
        self.assertEqual(scopes['buff'], BattleBehaviorScope.CALL)
        self.assertEqual(scopes['preset'], BattleBehaviorScope.BATTLE_KEY)
        self.assertEqual(owner._get_battle_behavior_scopes(
            owner.battle_config, 'default')['buff'], BattleBehaviorScope.BATTLE_KEY)

    def run_layers(self, layers):
        owner = self.owner()
        for name in ('before_run', 'check_time', 'goto_page', 'ui_click',
                     'click_battle', 'open_buff', 'gold_50', 'gold_100',
                     'close_buff', 'set_next_run'):
            setattr(owner, name, Mock())
        remaining = list(layers)
        owner.appear = Mock(side_effect=lambda rule: (
            not remaining if rule is owner.I_SE_FINISHED_1 else True))
        owner.find_battle = Mock(side_effect=lambda: remaining.pop(0))
        def battle(config, buff=None, battle_key='default'):
            owner._battle_context = owner._build_context(config, buff, battle_key)
            # 同一准备页反复识别时，开关和预设都不能重复执行。
            owner._handle_prepare(owner._battle_context, config)
            owner._handle_prepare(owner._battle_context, config)
            return True
        owner.run_general_battle = Mock(side_effect=battle)
        with patch('tasks.Secret.script_task.time.sleep'):
            with self.assertRaises(TaskEnd):
                owner.run()
        return owner

    def test_low_layers_open_and_sixth_layer_closes_in_same_battle_key(self):
        owner = self.run_layers(range(1, 9))
        commands = [call.args[0] for call in owner.check_and_open_buff.call_args_list]
        self.assertEqual(commands[0], [BuffClass.GOLD_50, BuffClass.GOLD_100])
        self.assertEqual(commands[1:5], [None] * 4)
        self.assertEqual(commands[5], [BuffClass.GOLD_50_CLOSE, BuffClass.GOLD_100_CLOSE])
        self.assertEqual(commands[6:], [None, None])
        owner.switch_preset_team.assert_called_once()
        owner.gold_50.assert_called_once_with(False)
        owner.gold_100.assert_called_once_with(False)

    def test_starting_at_sixth_layer_closes_without_opening(self):
        owner = self.run_layers([6, 7])
        self.assertEqual(owner.check_and_open_buff.call_args_list[0].args[0],
                         [BuffClass.GOLD_50_CLOSE, BuffClass.GOLD_100_CLOSE])


if __name__ == '__main__':
    unittest.main()
