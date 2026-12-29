# Draft Homebrew cask, not published. It belongs in a tap of our own: a repo named homebrew-tap, in Casks/skill-studio.rb.
# The version and sha256 are those of the real 0.5.6 for Apple chips, so the shape can be read against a file that exists.
# With one build for both chips, `arch` and the two hashes become one line each.
cask "skill-studio" do
  arch arm: "arm64", intel: "intel"

  version "0.5.6"
  sha256 arm:   "5e4aaf7b56651779a6eb9297df105e750aed08411fad8da37377997765df838d",
         intel: "01a9bfc2b39ac0a6331b8b59e3f415867ddaf6f7d10f91fde84767d4cfd54661"

  url "https://github.com/sergical/skill-studio/releases/download/v#{version}/Skill-Studio-#{arch}.dmg"
  name "Skill Studio"
  desc "See and switch the skills of your coding agents"
  homepage "https://github.com/sergical/skill-studio"

  livecheck do
    url "https://github.com/sergical/skill-studio/releases/latest/download/latest.json"
    strategy :json do |json|
      json["version"]
    end
  end

  # The app updates itself, so `brew upgrade` leaves it alone unless asked.
  auto_updates true
  depends_on macos: :sequoia

  app "Skill Studio.app"
  binary "#{appdir}/Skill Studio.app/Contents/MacOS/skill-studio"

  uninstall quit: "com.skillstudio.app"

  # `brew uninstall --zap` only. ~/.skill-studio stays out: it holds the person's own choices.
  zap trash: [
    "~/Library/Application Support/com.skillstudio.app",
    "~/Library/Caches/com.skillstudio.app",
    "~/Library/WebKit/com.skillstudio.app",
  ]
end
