<?php
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Capsule\Manager as Capsule;

class HomebrewInfoMakeOutdatedCountNullable extends Migration
{
    private $tableName = 'homebrew_info';

    public function up()
    {
        $capsule = new Capsule();
        
        // Make homebrew_outdated_count nullable to prevent constraint violations
        if ($capsule::schema()->hasColumn($this->tableName, 'homebrew_outdated_count')) {
            $capsule::schema()->table($this->tableName, function (Blueprint $table) {
                $table->integer('homebrew_outdated_count')->nullable()->change();
            });
        }
    }

    public function down()
    {
        $capsule = new Capsule();
        
        // Revert to NOT NULL with default 0
        if ($capsule::schema()->hasColumn($this->tableName, 'homebrew_outdated_count')) {
            $capsule::schema()->table($this->tableName, function (Blueprint $table) {
                $table->integer('homebrew_outdated_count')->default(0)->change();
            });
        }
    }
}
