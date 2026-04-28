---
id: "010"
title: "TuiApp に F9/F10 アクションと on_button_pressed 分岐を追加"
status: done
priority: 2
dependencies: ["008", "009"]
estimated_complexity: medium
---

# Task: TuiApp に F9/F10 アクションと on_button_pressed 分岐を追加

## Goal

`TuiApp.BINDINGS` に F9 / F10 を追加し、`action_toggle_git_collapse` / `action_toggle_ai_collapse` を実装する。`on_button_pressed` に `#collapse-git` / `#collapse-ai` 分岐を追加する。Splitter ドラッグとの競合を防ぐため、Button 側で `event.stop()` する。

## Interfaces

```python
class TuiApp(App):
    BINDINGS = [
        # ... 既存 Ctrl+S/R/G/A/Q/B 等 ...
        Binding("f9", "toggle_git_collapse", "Git collapse"),   # 🔵 NEW
        Binding("f10", "toggle_ai_collapse", "AI collapse"),    # 🔵 NEW
    ]

    def action_toggle_git_collapse(self) -> None:
        """🔵 F9 から呼ばれる。"""
        toggle_pane_collapse(self, "git")

    def action_toggle_ai_collapse(self) -> None:
        """🔵 F10 から呼ばれる。"""
        toggle_pane_collapse(self, "ai")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """🔵 既存 #toggle-right に加え #collapse-git / #collapse-ai 分岐を追加。"""
        bid = event.button.id
        if bid == "toggle-right":
            event.stop()
            self.action_toggle_right_pane()
        elif bid == "collapse-git":
            event.stop()  # 🔵 Splitter ドラッグ抑止
            toggle_pane_collapse(self, "git")
        elif bid == "collapse-ai":
            event.stop()
            toggle_pane_collapse(self, "ai")
```

`Splitter.on_mouse_down` 側でも、ボタン上のクリックでは drag を開始しないようガードを入れる:

```python
class Splitter(Static):
    def on_mouse_down(self, event: events.MouseDown) -> None:
        # 🔵 Container 化された場合: ボタン領域のクリックは Button 側で event.stop() されるため
        # Splitter までイベントが伝播せず、自然に drag が開始されない。
        # 念のため event.button.id が collapse-* なら早期 return する保険も検討。
        ...
```

> 信号機: 全 🔵

## Test Strategy

- [ ] F9 押下で `#git` の折りたたみがトグルされる (Pilot で `pilot.press("f9")`)
- [ ] F10 押下で `#ai` の折りたたみがトグルされる
- [ ] `#collapse-git` Button クリックで Git ペインが折りたたまれ、再クリックで展開される
- [ ] `#collapse-ai` Button クリックで AI ペインが折りたたまれ、再クリックで展開される
- [ ] ボタンクリック時に Splitter のドラッグ (高さ変更) が発生しない (`#git.styles.height` が変化しない)
- [ ] Footer に `F9 Git collapse` / `F10 AI collapse` が表示される
- [ ] 既存 BINDINGS (Ctrl+S/R/G/A/Q/B) と衝突しない (Pilot で各キーの既存挙動を確認)

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/tui_app.py` (BINDINGS 定義箇所、`on_button_pressed`)
  - `src/aidd_fv/commands/tui_pane_state.py` (`toggle_pane_collapse` from Task 008)
- 実装のヒント:
  - `event.stop()` は Textual Event のメソッド。Splitter の `on_mouse_down` を呼ばせないために必須
  - PRD リスク §8.1 「Button が Splitter のドラッグハンドラとイベント競合」対策
- 注意事項:
  - F9/F10 が古い tmux で送信されない可能性 → ボタン併設で代替手段を確保 (PRD §8.2)

## Files

- 変更: `src/aidd_fv/commands/tui_app.py`
- (場合により) 変更: `src/aidd_fv/commands/widgets/splitter.py` (mouse_down ガード)
- テスト: `tests/test_pane_collapse_e2e.py` (Task 013 で実装。本タスクではユニット相当のスモークのみ)
