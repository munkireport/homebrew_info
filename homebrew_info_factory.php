<?php

/** @var \Illuminate\Database\Eloquent\Factory $factory */
$factory->define(Homebrew_info_model::class, function (Faker\Generator $faker) {
    $outdated = $faker->numberBetween(0, 12);
    $needsUpdate = $faker->boolean(30);

    return [
        'core_tap_head' => bin2hex(random_bytes(20)),
        'core_tap_origin' => 'https://github.com/Homebrew/homebrew-core',
        'core_tap_last_commit' => $faker->dateTimeBetween('-14 days')->format('Y-m-d'),
        'head' => bin2hex(random_bytes(20)),
        'last_commit' => $faker->dateTimeBetween('-14 days')->format('Y-m-d'),
        'origin' => 'https://github.com/Homebrew/brew',
        'homebrew_bottle_domain' => '',
        'homebrew_cellar' => '/opt/homebrew/Cellar',
        'homebrew_prefix' => '/opt/homebrew',
        'homebrew_repository' => '/opt/homebrew',
        'homebrew_version' => $faker->numerify('#.#.#'),
        'homebrew_ruby' => '/opt/homebrew/Library/Homebrew/vendor/portable-ruby/current/bin/ruby',
        'command_line_tools' => $faker->numerify('##.#.#.0.1.############'),
        'cpu' => $faker->randomElement(['arm_ventura', 'arm_sonoma', 'arm_sequoia', 'arm_tahoe']),
        'git' => $faker->numerify('#.#.#'),
        'clang' => $faker->numerify('##.#.#'),
        'java' => 'N/A',
        'perl' => '/usr/bin/perl',
        'python' => '/opt/homebrew/bin/python3',
        'ruby' => '/opt/homebrew/opt/ruby/bin/ruby',
        'x11' => 'N/A',
        'xcode' => $faker->numerify('##.#.#'),
        'macos' => $faker->randomElement(['14.7', '15.2', '15.3', '26.0']),
        'homebrew_git_config_file' => '/opt/homebrew/.git/config',
        'homebrew_noanalytics_this_run' => $faker->boolean(20) ? 'true' : 'false',
        'curl' => $faker->numerify('#.#.#'),
        'core_cask_tap' => 'https://github.com/Homebrew/homebrew-cask',
        'homebrew_cask_opts' => '',
        'homebrew_make_jobs' => (string) $faker->randomElement([4, 8, 10, 12]),
        'rosetta_2' => 'false',
        'homebrew_repository_status' => $needsUpdate ? 'dirty' : 'clean',
        'homebrew_outdated_count' => $outdated,
        'homebrew_outdated_packages' => $outdated
            ? implode(',', $faker->randomElements(['git', 'wget', 'node', 'python@3.12', 'ffmpeg', 'jq'], min(3, $outdated)))
            : '',
        'homebrew_needs_update' => $needsUpdate ? 1 : 0,
    ];
});
