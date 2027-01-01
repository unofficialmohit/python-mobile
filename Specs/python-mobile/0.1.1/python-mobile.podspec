# Generated from versions.toml by `uv run python-mobile-tools render`. Do not edit.
Pod::Spec.new do |s|
  s.name = 'python-mobile'
  s.module_name = 'PythonMobile'
  s.version = '0.1.1'
  s.summary = 'Python 3.15.3 inside your app, with no build scripts.'
  s.homepage = 'https://github.com/unofficialmohit/python-mobile'
  s.license = { :type => 'MIT', :file => 'LICENSE' }
  s.author = 'python-mobile contributors'
  s.source = { :http => 'https://github.com/unofficialmohit/python-mobile/releases/download/0.1.1/python-mobile-cocoapods.zip', :sha256 => 'd01d990bd88d7370e36ff4b0beba1d1212ee70f4a93a1a0c32a961feed4807c8' }

  s.platform = :ios, '15.0'
  s.swift_versions = ['6.0']
  # linked into the app itself, next to Python.framework, instead of into a framework of its own
  s.static_framework = true
  # Xcode's script sandbox stops CocoaPods from copying any dynamic framework into an app. New Xcode projects turn it
  # on, so without this line their first build fails: https://github.com/CocoaPods/CocoaPods/issues/11946
  s.user_target_xcconfig = { 'ENABLE_USER_SCRIPT_SANDBOXING' => 'NO' }
  s.source_files = 'native/CPythonRuntime/**/*.{h,c}', 'ios/Sources/PythonMobile/**/*.swift'
  s.public_header_files = 'native/CPythonRuntime/include/*.h'
  s.vendored_frameworks = 'build/ios/artifacts/Python.xcframework'
end
