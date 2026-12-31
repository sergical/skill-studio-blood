# For Homebrew. It goes into a repo of our own named homebrew-tap, as Casks/skill-studio.rb. ship/lists.py fills in the version
# and the checksum. There is no `auto_updates`: the app leaves its updates to Homebrew, so `brew upgrade` has to bring them.
cask "skill-studio" do
  version "0.0.0"
  sha256 "0000000000000000000000000000000000000000000000000000000000000000"

  url "https://github.com/sergical/skill-studio/releases/download/v#{version}/Skill-Studio.dmg"
  name "Skill Studio"
  desc "See and switch the skills of your coding agents"
  homepage "https://github.com/sergical/skill-studio"

  livecheck do
    url :url
    strategy :github_latest
  end

  depends_on macos: :sequoia

  app "Skill Studio.app"
  binary "#{appdir}/Skill Studio.app/Contents/Helpers/skill-studio"

  uninstall quit: "com.skillstudio.app"

  # Only for `brew uninstall --zap`. The person's choices, in ~/.agents, stay.
  zap trash: [
    "~/Library/Application Support/com.skillstudio.app",
    "~/Library/Caches/com.skillstudio.app",
    "~/Library/Caches/com.skillstudio.app.sparkle",
    "~/Library/HTTPStorages/com.skillstudio.app",
    "~/Library/Preferences/com.skillstudio.app.plist",
    "~/Library/Saved Application State/com.skillstudio.app.savedState",
    "~/Library/WebKit/com.skillstudio.app",
  ]
end
