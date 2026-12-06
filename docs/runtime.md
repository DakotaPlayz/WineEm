# Runtime design

The Android UI is native; Windows applications will run through a separate compatibility runtime. Do not claim native ARM game execution.

- Evaluate Wine with Box64/WoW64 or an alternative that supports the actual PE architecture of the game. Verify the patcher and game executable independently.
- Provide a private app storage Wine prefix and an explicit user-selected game import via Android Storage Access Framework.
- Integrate display, audio, input and graphics translation; test a minimal Windows application before Wizard101.
- Map Android gamepad axes and buttons to guest keyboard/mouse events, release held input when losing focus, and expose configurable deadzones. The initial app only reports input.
- Keep game assets and credentials outside source control; honor runtime licenses and game terms.
- First acceptance test: launch a legally obtained Windows test executable on an ARM64 device, then test Wizard101 login, movement and combat.
