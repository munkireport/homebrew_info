#!/usr/local/munkireport/munkireport-python3

# Version: 1.8 - Skip brew when Xcode/CLT is missing; filesystem fallback without CLT popup
VERSION = '1.8'

import subprocess
import os
import plistlib
import re
import pwd
import platform
import shutil

def developer_dir_has_clang():
    """True only if the selected developer dir already has clang.

    Do not call xcrun, xcodebuild, or /usr/bin/clang — those shims can show
    the Command Line Tools install popup. xcode-select -p does not.
    """
    try:
        proc = subprocess.run(
            ['/usr/bin/xcode-select', '-p'],
            capture_output=True, text=True, timeout=5
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    if proc.returncode != 0:
        return False
    dev = (proc.stdout or '').strip()
    if not dev or not os.path.isdir(dev):
        return False
    for clang in (
        os.path.join(dev, 'usr', 'bin', 'clang'),
        os.path.join(dev, 'Toolchains', 'XcodeDefault.xctoolchain', 'usr', 'bin', 'clang'),
    ):
        if os.path.isfile(clang) and os.access(clang, os.X_OK):
            return True
    return False

def filesystem_prefix(brew):
    if brew and brew.startswith('/opt/homebrew'):
        return '/opt/homebrew'
    if brew and brew.startswith('/usr/local'):
        return '/usr/local'
    if brew:
        return os.path.dirname(os.path.dirname(os.path.abspath(brew)))
    return None

def homebrew_repository(prefix):
    if not prefix:
        return None
    if os.path.isdir(os.path.join(prefix, '.git')) or os.path.isdir(os.path.join(prefix, 'Library', 'Homebrew')):
        return prefix
    nested = os.path.join(prefix, 'Homebrew')
    if os.path.isdir(os.path.join(nested, '.git')):
        return nested
    return prefix

def git_config_value(config_path, section, key):
    if not config_path or not os.path.isfile(config_path):
        return None
    current = None
    try:
        with open(config_path, 'r') as f:
            for raw in f:
                line = raw.strip()
                if line.startswith('[') and line.endswith(']'):
                    current = line[1:-1].strip()
                    continue
                if current == section and '=' in line:
                    name, value = line.split('=', 1)
                    if name.strip() == key:
                        return value.strip()
    except IOError:
        return None
    return None

def git_head_hash(repo):
    git_dir = os.path.join(repo, '.git')
    head_path = os.path.join(git_dir, 'HEAD')
    try:
        with open(head_path, 'r') as f:
            head = f.read().strip()
    except IOError:
        return None
    if head.startswith('ref:'):
        ref = head.split(':', 1)[1].strip()
        ref_path = os.path.join(git_dir, ref)
        try:
            with open(ref_path, 'r') as f:
                return f.read().strip()
        except IOError:
            return None
    return head or None

def xcode_version_from_disk():
    for path in (
        '/Applications/Xcode.app/Contents/version.plist',
        '/Applications/Xcode.app/Contents/Info.plist',
    ):
        if not os.path.isfile(path):
            continue
        try:
            with open(path, 'rb') as f:
                data = plistlib.load(f)
            version = data.get('CFBundleShortVersionString')
            if version:
                return str(version)
        except Exception:
            pass
    return None

def clt_version_from_disk():
    try:
        proc = subprocess.run(
            ['/usr/sbin/pkgutil', '--pkg-info=com.apple.pkg.CLTools_Executables'],
            capture_output=True, text=True, timeout=5
        )
        if proc.returncode != 0:
            return None
        for line in proc.stdout.splitlines():
            if line.startswith('version:'):
                return line.split(':', 1)[1].strip()
    except (OSError, subprocess.TimeoutExpired):
        return None
    return None

def clang_version_from_disk():
    """Run the real clang binary under the developer dir, never /usr/bin/clang."""
    try:
        proc = subprocess.run(
            ['/usr/bin/xcode-select', '-p'],
            capture_output=True, text=True, timeout=5
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    dev = (proc.stdout or '').strip()
    for clang in (
        os.path.join(dev, 'usr', 'bin', 'clang'),
        os.path.join(dev, 'Toolchains', 'XcodeDefault.xctoolchain', 'usr', 'bin', 'clang'),
    ):
        if not (os.path.isfile(clang) and os.access(clang, os.X_OK)):
            continue
        try:
            ver = subprocess.run(
                [clang, '--version'],
                capture_output=True, text=True, timeout=5
            )
            if ver.returncode == 0 and ver.stdout.strip():
                return ver.stdout.splitlines()[0].strip()
        except (OSError, subprocess.TimeoutExpired):
            continue
    return None

def homebrew_needs_update_from_github(current_version):
    if not current_version or current_version == 'Unknown' or current_version.startswith('>='):
        return False
    try:
        import urllib.request
        import json
        import ssl
        ssl_context = ssl.create_default_context()
        ssl_context.check_hostname = False
        ssl_context.verify_mode = ssl.CERT_NONE
        request = urllib.request.Request(
            'https://api.github.com/repos/Homebrew/brew/releases/latest'
        )
        with urllib.request.urlopen(request, context=ssl_context, timeout=10) as response:
            latest = json.loads(response.read().decode()).get('tag_name', '').lstrip('v')
        current = current_version.split('-')[0].strip()
        return bool(latest) and current != latest
    except Exception:
        return False

def get_homebrew_prefix(brew, homebrew_owner, user_home):
    """Prefix from disk; brew --prefix only when clang is already present."""
    if developer_dir_has_clang() and homebrew_owner and user_home:
        try:
            prefix_cmd = f"launchctl asuser {pwd.getpwnam(homebrew_owner).pw_uid} sudo -u {homebrew_owner} env HOME={user_home} PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin {brew} --prefix 2>/dev/null"
            result = subprocess.run(prefix_cmd, shell=True, capture_output=True, text=True)
            if result.returncode == 0 and result.stdout.strip():
                return result.stdout.strip()
        except Exception:
            pass
    return filesystem_prefix(brew)

def get_brew_info(brew):
    # Get homebrew's owner because it runs everything in the user's context
    try:
        homebrew_owner = pwd.getpwuid(os.stat(brew).st_uid).pw_name
        user_home = pwd.getpwnam(homebrew_owner).pw_dir
    except (KeyError, OSError):
        # If we can't determine the owner or user doesn't exist, try to find a valid user
        # or use the current user as fallback
        homebrew_owner = None
        user_home = None
    
    cachedir = '%s/cache' % os.path.dirname(os.path.realpath(__file__))

    # Ensure cache directory exists
    if not os.path.exists(cachedir):
        os.makedirs(cachedir)

    if not developer_dir_has_clang():
        print("Skipping brew config (no usable Xcode/CLT) - using filesystem")
        return get_basic_homebrew_info(cachedir, brew)

    # Try environment-based approach first (most reliable for multi-user scenarios)
    env_cmd = f"env HOME=/tmp PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin HOMEBREW_PREFIX={os.path.dirname(os.path.dirname(brew))} {brew} config > {cachedir}/homebrew_info.txt 2>/dev/null"
    exit_code = os.system(env_cmd)
    
    # If that fails, try launchctl asuser (for single-user scenarios)
    if exit_code != 0 and homebrew_owner and user_home:
        try:
            launchctl_cmd = f"launchctl asuser {pwd.getpwnam(homebrew_owner).pw_uid} sudo -u {homebrew_owner} env HOME={user_home} PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin {brew} config > {cachedir}/homebrew_info.txt 2>/dev/null"
            exit_code = os.system(launchctl_cmd)
        except KeyError:
            # User doesn't exist, try direct sudo instead
            launchctl_cmd = f"sudo -u {homebrew_owner} env HOME={user_home} PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin {brew} config > {cachedir}/homebrew_info.txt 2>/dev/null"
            exit_code = os.system(launchctl_cmd)
    elif exit_code != 0:
        # No valid user found, try running as current user (root)
        launchctl_cmd = f"{brew} config > {cachedir}/homebrew_info.txt 2>/dev/null"
        exit_code = os.system(launchctl_cmd)
    
    # Also check for outdated packages
    if exit_code == 0:
        # Check for outdated packages
        if homebrew_owner and user_home:
            try:
                outdated_cmd = f"launchctl asuser {pwd.getpwnam(homebrew_owner).pw_uid} sudo -u {homebrew_owner} env HOME={user_home} PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin {brew} outdated > {cachedir}/homebrew_outdated.txt 2>/dev/null"
                os.system(outdated_cmd)
            except KeyError:
                # User doesn't exist, try direct sudo instead
                outdated_cmd = f"sudo -u {homebrew_owner} env HOME={user_home} PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin {brew} outdated > {cachedir}/homebrew_outdated.txt 2>/dev/null"
                os.system(outdated_cmd)
        else:
            # No valid user found, try running as current user (root)
            outdated_cmd = f"{brew} outdated > {cachedir}/homebrew_outdated.txt 2>/dev/null"
            os.system(outdated_cmd)
    
    # If that fails, try with login shell
    if exit_code != 0 and homebrew_owner:
        brew_cmd = f"/usr/bin/sudo -i -u {homebrew_owner} {brew} config > {cachedir}/homebrew_info.txt 2>/dev/null"
        exit_code = os.system(brew_cmd)
    
    # Check if the command failed
    if exit_code != 0:
        # Try to get basic homebrew info without config command
        # First try with environment setup as current user (most likely to work in multi-user scenarios)
        env_cmd = f"env HOME=/tmp PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin HOMEBREW_PREFIX={os.path.dirname(os.path.dirname(brew))} {brew} --version > {cachedir}/homebrew_version.txt 2>/dev/null"
        basic_exit_code = os.system(env_cmd)
        
        # If that fails, try running as current user (if we're already the homebrew owner)
        if basic_exit_code != 0 and os.getuid() == os.stat(brew).st_uid:
            direct_cmd = f"{brew} --version > {cachedir}/homebrew_version.txt 2>/dev/null"
            basic_exit_code = os.system(direct_cmd)
        
        # If that fails, try with sudo (as last resort)
        if basic_exit_code != 0 and homebrew_owner and user_home:
            basic_cmd = f"/usr/bin/sudo -E -u {homebrew_owner} env HOME={user_home} PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin {brew} --version > {cachedir}/homebrew_version.txt 2>/dev/null"
            basic_exit_code = os.system(basic_cmd)
        
        if basic_exit_code != 0:
            print("All Homebrew detection methods failed - using filesystem-based fallback")
            result = get_basic_homebrew_info(cachedir, brew)
            if result:
                print(f"Filesystem-based detection successful: {result.get('desc', 'Unknown')}")
            return result
        
        # Process basic version info
        return get_basic_homebrew_info(cachedir, brew)

    result = {}

    # Check if the file exists and is readable
    info_file = cachedir+"/homebrew_info.txt"
    if not os.path.exists(info_file):
        print("Homebrew config file not found - using basic detection")
        return get_basic_homebrew_info(cachedir, brew)
    
    try:
        with open(info_file, 'r') as f:
            lines = f.readlines()
    except IOError as e:
        print(f"Error reading Homebrew config file: {e} - using basic detection")
        return get_basic_homebrew_info(cachedir, brew)

    for item in lines:
        if "HOMEBREW_VERSION: " in item:
            # Store config version as fallback, but we'll use brew --version as primary
            config_version = item.replace("HOMEBREW_VERSION: ", "").strip()
            # Don't set it yet, we'll set it after trying brew --version
        elif "ORIGIN: " in item:
            result['origin'] = item.replace("ORIGIN: ", "").strip()
        elif "HEAD: " in item:
            result['core_tap_head'] = item.replace("HEAD: ", "").strip()
        elif "Last commit: " in item:
            result['last_commit'] = item.replace("Last commit: ", "").strip()
        elif "Core tap: " in item:
            result['core_tap_origin'] = item.replace("Core tap: ", "").strip()
        elif "Core cask tap: " in item:
            result['core_cask_tap'] = item.replace("Core cask tap: ", "").strip() #######
        elif "HOMEBREW_PREFIX: " in item:
            result['homebrew_prefix'] = item.replace("HOMEBREW_PREFIX: ", "").strip()
        elif "HOMEBREW_CASK_OPTS: " in item:
            result['homebrew_cask_opts'] = item.replace("HOMEBREW_CASK_OPTS: ", "").strip() #######
        elif "HOMEBREW_MAKE_JOBS: " in item:
            result['homebrew_make_jobs'] = item.replace("HOMEBREW_MAKE_JOBS: ", "").strip() #######
        elif "Homebrew Ruby: " in item:
            result['homebrew_ruby'] = item.replace("Homebrew Ruby: ", "").strip()
        elif "Clang: " in item:
            result['clang'] = item.replace("Clang: ", "").strip()
        elif "CPU: " in item:
            result['cpu'] = item.replace("CPU: ", "").strip()
        elif "Git: " in item:
            result['git'] = item.replace("Git: ", "").strip()
        elif "Curl: " in item:
            result['curl'] = item.replace("Curl: ", "").strip()
        elif "macOS: " in item:
            result['macos'] = item.replace("macOS: ", "").strip()
        elif "Java: " in item:
            result['java'] = item.replace("Java: ", "").strip()
        elif "Perl: " in item:
            result['perl'] = item.replace("Perl: ", "").strip()
        elif "Python: " in item:
            result['python'] = item.replace("Python: ", "").strip()
        elif "Ruby: " in item and "Homebrew Ruby: " not in item:
            result['ruby'] = item.replace("Ruby: ", "").strip()
        elif "X11: " in item:
            result['x11'] = item.replace("X11: ", "").strip()
        elif "CLT: " in item:
            result['command_line_tools'] = item.replace("CLT: ", "").strip()
        elif "Xcode: " in item:
            result['xcode'] = item.replace("Xcode: ", "").strip()
        elif "Rosetta 2: " in item:
            result['rosetta_2'] = item.replace("Rosetta 2: ", "").strip() #######

    # Check if Homebrew itself needs updating by comparing with GitHub latest version
    homebrew_needs_update = False
    
    try:
        # Get current version from brew --version
        current_version = None
        if homebrew_owner and user_home:
            try:
                version_cmd = f"launchctl asuser {pwd.getpwnam(homebrew_owner).pw_uid} sudo -u {homebrew_owner} env HOME={user_home} PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin {brew} --version 2>/dev/null"
                version_result = subprocess.run(version_cmd, shell=True, capture_output=True, text=True)
            except KeyError:
                version_cmd = f"sudo -u {homebrew_owner} env HOME={user_home} PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin {brew} --version 2>/dev/null"
                version_result = subprocess.run(version_cmd, shell=True, capture_output=True, text=True)
        else:
            version_cmd = f"{brew} --version 2>/dev/null"
            version_result = subprocess.run(version_cmd, shell=True, capture_output=True, text=True)
        
        if version_result.returncode == 0 and version_result.stdout.strip():
            version_output = version_result.stdout.strip()
            if "Homebrew" in version_output:
                current_version = version_output.replace("Homebrew", "").strip()
                if "(" in current_version:
                    current_version = current_version.split("(")[0].strip()
        
        # Get latest version from GitHub API
        if current_version and not current_version.startswith(">="):
            try:
                import urllib.request
                import json
                import ssl
                
                # Create SSL context that doesn't verify certificates (for corporate environments)
                ssl_context = ssl.create_default_context()
                ssl_context.check_hostname = False
                ssl_context.verify_mode = ssl.CERT_NONE
                
                # Get latest release from GitHub API
                api_url = "https://api.github.com/repos/Homebrew/brew/releases/latest"
                request = urllib.request.Request(api_url)
                with urllib.request.urlopen(request, context=ssl_context, timeout=10) as response:
                    data = json.loads(response.read().decode())
                    latest_version = data['tag_name'].lstrip('v')  # Remove 'v' prefix
                
                # Compare versions (simple string comparison works for semantic versions)
                if current_version != latest_version:
                    homebrew_needs_update = True
                else:
                    homebrew_needs_update = False
                    
            except Exception as e:
                print(f"Could not check latest version from GitHub: {e}")
                homebrew_needs_update = False
        else:
            # Can't determine current version or it's a range (like >=4.3.0)
            homebrew_needs_update = False
            
    except Exception:
        # Fall back to false if update check fails
        homebrew_needs_update = False
    
    result['homebrew_needs_update'] = homebrew_needs_update
    
    # Get the actual Homebrew version using brew --version (more reliable than config)
    version_set = False
    try:
        # Try launchctl asuser first
        if homebrew_owner and user_home:
            try:
                version_cmd = f"launchctl asuser {pwd.getpwnam(homebrew_owner).pw_uid} sudo -u {homebrew_owner} env HOME={user_home} PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin {brew} --version 2>/dev/null"
                version_result = subprocess.run(version_cmd, shell=True, capture_output=True, text=True)
            except KeyError:
                # User doesn't exist, try direct sudo instead
                version_cmd = f"sudo -u {homebrew_owner} env HOME={user_home} PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin {brew} --version 2>/dev/null"
                version_result = subprocess.run(version_cmd, shell=True, capture_output=True, text=True)
        else:
            # No valid user found, try running as current user (root)
            version_cmd = f"{brew} --version 2>/dev/null"
            version_result = subprocess.run(version_cmd, shell=True, capture_output=True, text=True)
        
        if version_result.returncode == 0 and version_result.stdout.strip():
            version_output = version_result.stdout.strip()
            # Extract version from output like "Homebrew 4.2.15" or "Homebrew >=4.3.0 (shallow or no git repository)"
            if "Homebrew" in version_output:
                # Extract just the version part, handling both normal and shallow repo cases
                version_part = version_output.replace("Homebrew", "").strip()
                if "(" in version_part:
                    # Handle cases like ">=4.3.0 (shallow or no git repository)"
                    version_part = version_part.split("(")[0].strip()
                result['homebrew_version'] = version_part
                version_set = True
    except Exception:
        pass
    
    # Fall back to config version if brew --version failed
    if not version_set and 'config_version' in locals():
        result['homebrew_version'] = config_version

    # Check for outdated packages
    outdated_file = cachedir + "/homebrew_outdated.txt"
    if os.path.exists(outdated_file):
        try:
            with open(outdated_file, 'r') as f:
                outdated_content = f.read()
                # Check if there are any actual outdated packages
                if "No outdated packages" in outdated_content or "No outdated formulae" in outdated_content:
                    result['homebrew_outdated_count'] = 0
                    result['homebrew_outdated_packages'] = "None"
                else:
                    # Parse the output to find package names
                    lines = outdated_content.split('\n')
                    outdated_packages = []
                    for line in lines:
                        line = line.strip()
                        # Skip empty lines, headers, and progress messages
                        if line and not line.startswith('==>') and not line.startswith('Updating') and not line.startswith('Already up-to-date'):
                            # Extract package name (first word before any spaces or version info)
                            package_name = line.split()[0] if line.split() else ''
                            if package_name and package_name not in outdated_packages:
                                outdated_packages.append(package_name)
                    
                    result['homebrew_outdated_count'] = len(outdated_packages)
                    if outdated_packages:
                        result['homebrew_outdated_packages'] = ', '.join(outdated_packages[:10])  # Limit to first 10 packages
                        if len(outdated_packages) > 10:
                            result['homebrew_outdated_packages'] += f" (and {len(outdated_packages) - 10} more)"
                    else:
                        result['homebrew_outdated_packages'] = "None"
        except IOError:
            result['homebrew_outdated_count'] = 0
            result['homebrew_outdated_packages'] = "Unknown"
    else:
        result['homebrew_outdated_count'] = 0
        result['homebrew_outdated_packages'] = "Unknown"

    # Cleanup after ourselves
    try:
        os.remove(cachedir+"/homebrew_info.txt")
        os.remove(cachedir+"/homebrew_outdated.txt")
    except OSError:
        pass

    return result

def get_brew_config(brew_config):

    config = {}

    # Process config
    for line in open(brew_config).readlines():

        config['homebrew_git_config_file'] = brew_config
        if "analyticsdisabled = true" in line :
            config["homebrew_noanalytics_this_run"] = "1"
            break
        if "analyticsdisabled = false" in line :
            config["homebrew_noanalytics_this_run"] = "0"
            break
        # elif "  analyticsmessage = " in line:
        #     config["ringer"] = line.replace("   analyticsmessage = ", ")").strip()
        # elif "  caskanalyticsmessage = " in line:
        #     config["ringer"] = line.replace("   caskanalyticsmessage = ", ")").strip()
        # elif "  donationmessage = " in line:
        #     config["ringer"] = line.replace("   donationmessage = ", ")").strip()
        # elif "  influxanalyticsmessage = " in line:
        #     config["ringer"] = line.replace("   influxanalyticsmessage = ", ")").strip()
    return config

def get_basic_homebrew_info(cachedir, brew):
    """Best Homebrew info from disk. Never invoke brew, xcrun, or /usr/bin clang/git shims."""
    result = {}
    prefix = filesystem_prefix(brew) or '/opt/homebrew'
    repo = homebrew_repository(prefix)
    git_config = os.path.join(repo, '.git', 'config') if repo else None

    result['homebrew_prefix'] = prefix
    result['homebrew_cellar'] = os.path.join(prefix, 'Cellar')
    if repo:
        result['homebrew_repository'] = repo
    if git_config and os.path.isfile(git_config):
        result['homebrew_git_config_file'] = git_config

    version = git_config_value(git_config, 'homebrew', 'latesttag') if git_config else None
    if os.path.exists(os.path.join(cachedir, 'homebrew_version.txt')):
        try:
            with open(os.path.join(cachedir, 'homebrew_version.txt'), 'r') as f:
                version_line = f.read().strip()
            if "Homebrew" in version_line:
                version = version_line.replace("Homebrew", "").strip()
                if "(" in version:
                    version = version.split("(")[0].strip()
        except IOError:
            pass
    if version:
        result['homebrew_version'] = version

    origin = git_config_value(git_config, 'remote "origin"', 'url') if git_config else None
    if origin:
        result['origin'] = origin
        result['core_tap_origin'] = origin
    head = git_head_hash(repo) if repo else None
    if head:
        result['head'] = head
        result['core_tap_head'] = head

    analytics = git_config_value(git_config, 'homebrew', 'analyticsdisabled') if git_config else None
    if analytics == 'true':
        result['homebrew_noanalytics_this_run'] = '1'
    elif analytics == 'false':
        result['homebrew_noanalytics_this_run'] = '0'

    result['macos'] = platform.mac_ver()[0]
    try:
        result['cpu'] = platform.processor()
        result['python'] = platform.python_version()
    except Exception:
        pass

    xcode = xcode_version_from_disk()
    if xcode:
        result['xcode'] = xcode
    clt = clt_version_from_disk()
    if clt:
        result['command_line_tools'] = clt
    clang = clang_version_from_disk()
    if clang:
        result['clang'] = clang

    cellar_path = result['homebrew_cellar']
    if os.path.isdir(cellar_path):
        try:
            package_count = len([
                d for d in os.listdir(cellar_path)
                if os.path.isdir(os.path.join(cellar_path, d)) and not d.startswith('.')
            ])
            result['package_count'] = package_count
        except OSError:
            pass

    if 'homebrew_version' not in result:
        result['homebrew_version'] = 'Unknown'

    result['homebrew_needs_update'] = homebrew_needs_update_from_github(
        result.get('homebrew_version')
    )
    result['homebrew_outdated_packages'] = 'Unknown'

    try:
        version_txt = os.path.join(cachedir, 'homebrew_version.txt')
        if os.path.exists(version_txt):
            os.remove(version_txt)
    except OSError:
        pass

    return result

def main():
    """Main"""

    # Remove old homebrew_info.sh script, if it exists
    if os.path.isfile(os.path.dirname(os.path.realpath(__file__))+'/homebrew_info.sh'):
        os.remove(os.path.dirname(os.path.realpath(__file__))+'/homebrew_info.sh')
    
    # Check macOS version for compatibility issues
    try:
        major_version = int(platform.mac_ver()[0].split('.')[0])
        # Only use basic detection for truly problematic versions (if any)
        # macOS 26+ doesn't exist yet, so this check is disabled
        if major_version >= 99:  # Disabled - no known problematic versions
            print("macOS version not fully supported by Homebrew - using basic detection")
    except (ValueError, IndexError):
        major_version = 0

    # Find brew executable with improved detection
    brew = None
    if os.path.isfile('/opt/homebrew/bin/brew'):
        # Apple Silicon Mac (prioritize this)
        brew = "/opt/homebrew/bin/brew"
    elif os.path.isfile('/usr/local/bin/brew'):
        # Intel Mac
        brew = "/usr/local/bin/brew"
    else:
        # Try to find brew in PATH
        brew = shutil.which('brew')
    
    if not brew or not os.path.isfile(brew):
        # Create empty plist if Homebrew is not installed
        cachedir = '%s/cache' % os.path.dirname(os.path.realpath(__file__))
        if not os.path.exists(cachedir):
            os.makedirs(cachedir)
        output_plist = os.path.join(cachedir, 'homebrew_info.plist')
        try:
            with open(output_plist, 'wb') as fp:
                plistlib.dump({}, fp, fmt=plistlib.FMT_XML)
        except Exception:
            pass
        return
    else:
        try:
            # Use full detection for all supported macOS versions
            result = get_brew_info(brew)
            
            # If result is empty (e.g., due to missing user), try basic detection
            if not result:
                print("Full detection failed, trying basic detection")
                cachedir = os.path.dirname(os.path.realpath(__file__)) + '/cache'
                if not os.path.exists(cachedir):
                    os.makedirs(cachedir)
                result = get_basic_homebrew_info(cachedir, brew)
                
                # If basic detection also failed, provide minimal data
                if not result:
                    print("Basic detection also failed - providing minimal data")
                    result = {
                        'homebrew_prefix': '/opt/homebrew' if brew.startswith('/opt/homebrew') else '/usr/local',
                        'homebrew_version': 'Unknown',
                        'homebrew_needs_update': False,
                        'homebrew_outdated_packages': "Unknown",
                        'desc': 'Minimal Homebrew info (all detection methods failed)',
                        'macos': platform.mac_ver()[0]
                    }
            
            # Add git config info if we have a valid brew path
            if brew.startswith('/opt/homebrew'):
                result.update(get_brew_config('/opt/homebrew/.git/config'))
            elif brew.startswith('/usr/local'):
                result.update(get_brew_config('/usr/local/Homebrew/.git/config'))
        except Exception as e:
            print(f"Error collecting Homebrew data: {e}")
            # Only return minimal data if we have a valid brew executable
            # If brew is not found or invalid, return empty result
            if brew and os.path.isfile(brew):
                result = {
                    'homebrew_prefix': '/opt/homebrew' if brew.startswith('/opt/homebrew') else '/usr/local',
                    'homebrew_version': 'Unknown',
                    'homebrew_needs_update': False,
                    'homebrew_outdated_packages': "Unknown",
                    'desc': 'Homebrew data collection failed'
                }
            else:
                result = {}

    # Write results to cache (always write, even if empty)
    cachedir = '%s/cache' % os.path.dirname(os.path.realpath(__file__))
    if not os.path.exists(cachedir):
        os.makedirs(cachedir)
    
    output_plist = os.path.join(cachedir, 'homebrew_info.plist')
    try:
        with open(output_plist, 'wb') as fp:
            plistlib.dump(result if result else {}, fp, fmt=plistlib.FMT_XML)
    except Exception as e:
        # Fallback to JSON if plist fails
        try:
            json_output = os.path.join(cachedir, 'homebrew_info.json')
            with open(json_output, 'w') as fp:
                import json
                json.dump(result if result else {}, fp)
        except Exception:
            pass

if __name__ == "__main__":
    main()
