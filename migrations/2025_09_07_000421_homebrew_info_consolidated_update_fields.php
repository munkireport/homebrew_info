<?php
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Capsule\Manager as Capsule;

class HomebrewInfoConsolidatedUpdateFields extends Migration
{
    private $tableName = 'homebrew_info';

    public function up()
    {
        $capsule = new Capsule();
        
        // Add homebrew_repository_status column if it doesn't exist
        if (!$capsule::schema()->hasColumn($this->tableName, 'homebrew_repository_status')) {
            $capsule::schema()->table($this->tableName, function (Blueprint $table) {
                $table->string('homebrew_repository_status')->nullable();
            });
        }
        
        // Add homebrew_outdated_count column if it doesn't exist
        if (!$capsule::schema()->hasColumn($this->tableName, 'homebrew_outdated_count')) {
            $capsule::schema()->table($this->tableName, function (Blueprint $table) {
                $table->integer('homebrew_outdated_count')->default(0);
            });
        }
        
        // Add homebrew_outdated_packages column if it doesn't exist
        if (!$capsule::schema()->hasColumn($this->tableName, 'homebrew_outdated_packages')) {
            $capsule::schema()->table($this->tableName, function (Blueprint $table) {
                $table->text('homebrew_outdated_packages')->nullable();
            });
        }
        
        // Add homebrew_needs_update column if it doesn't exist
        if (!$capsule::schema()->hasColumn($this->tableName, 'homebrew_needs_update')) {
            $capsule::schema()->table($this->tableName, function (Blueprint $table) {
                $table->boolean('homebrew_needs_update')->nullable();
            });
        } else {
            // If column exists but is not nullable, make it nullable
            $capsule::schema()->table($this->tableName, function (Blueprint $table) {
                $table->boolean('homebrew_needs_update')->nullable()->change();
            });
        }
    }

    public function down()
    {
        $capsule = new Capsule();
        $capsule::schema()->table($this->tableName, function (Blueprint $table) {
            $table->dropColumn([
                'homebrew_repository_status',
                'homebrew_outdated_count', 
                'homebrew_outdated_packages',
                'homebrew_needs_update'
            ]);
        });
    }
}
