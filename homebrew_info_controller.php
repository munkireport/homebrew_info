<?php 

/**
 * homebrew_info module class
 *
 * @package munkireport
 * @author tuxudo
 **/
class Homebrew_info_controller extends Module_controller
{
    /*** Protect methods with auth! ****/
    function __construct()
    {
        // Store module path
        $this->module_path = dirname(__FILE__);
    }

    /**
     * Default method
     * @author tuxudo
     *
     **/
    function index()
    {
        echo "You've loaded the homebrew_info module!";
    }

    /**
     * Retrieve data in json format
     *
     **/
    public function get_tab_data($serial_number = '')
    {
        // Remove non-serial number characters
        $serial_number = preg_replace("/[^A-Za-z0-9_\-]/", '', $serial_number);

        $obj = new View();

        if (! $this->authorized()) {
            $obj->view('json', array('msg' => 'Not authorized'));
            return;
        }

        $sql = "SELECT homebrew_version, homebrew_noanalytics_this_run, core_tap_head, core_tap_origin, core_tap_last_commit, core_cask_tap, head, last_commit, origin, homebrew_bottle_domain, homebrew_cellar, homebrew_prefix, homebrew_repository, homebrew_git_config_file, homebrew_ruby, homebrew_cask_opts, homebrew_make_jobs, command_line_tools, cpu, git, clang, curl, java, perl, python, ruby, x11, xcode, macos, rosetta_2, homebrew_outdated_count, homebrew_outdated_packages, homebrew_needs_update
                        FROM homebrew_info 
                        WHERE serial_number = ?";

        $queryobj = new Homebrew_info_model();
        $homebrew_info_tab = $queryobj->query($sql, [$serial_number]);
        $row = $homebrew_info_tab[0] ?? null;
        $obj->view('json', array('msg' => $row ? current(array('msg' => $row)) : null));
    }

    /**
     * Compare two version strings using semantic versioning
     *
     * @param string $version1
     * @param string $version2
     * @return int Returns -1 if v1 < v2, 0 if equal, 1 if v1 > v2
     */
    private function compareVersions($version1, $version2)
    {
        if (empty($version1) || empty($version2)) {
            return 0; // Can't compare if either is empty
        }
        
        // Normalize versions by removing non-numeric/dot characters and 'v' prefix
        $v1_clean = preg_replace('/[^\d.]/', '', $version1);
        $v2_clean = preg_replace('/[^\d.]/', '', $version2);
        
        // Split by dots and convert to integers
        $v1_parts = array_map('intval', explode('.', $v1_clean));
        $v2_parts = array_map('intval', explode('.', $v2_clean));
        
        // Pad shorter version with zeros
        $max_length = max(count($v1_parts), count($v2_parts));
        $v1_parts = array_pad($v1_parts, $max_length, 0);
        $v2_parts = array_pad($v2_parts, $max_length, 0);
        
        for ($i = 0; $i < $max_length; $i++) {
            if ($v1_parts[$i] < $v2_parts[$i]) {
                return -1;
            } elseif ($v1_parts[$i] > $v2_parts[$i]) {
                return 1;
            }
        }
        
        return 0; // Versions are equal
    }

    /**
     * Get homebrew versions for widget
     *
     **/
    public function get_versions()
    {
        $obj = new View();

        if (! $this->authorized()) {
            $obj->view('json', array('msg' => 'Not authorized'));
            return;
        }

        $sql = "SELECT homebrew_version as label, COUNT(*) as count 
                FROM homebrew_info 
                LEFT JOIN reportdata USING (serial_number)
                ".get_machine_group_filter()."
                AND homebrew_version IS NOT NULL AND homebrew_version != ''
                GROUP BY homebrew_version
                ORDER BY homebrew_version DESC";

        $queryobj = new Homebrew_info_model();
        $result = $queryobj->query($sql);
        
        // Sort results using proper version comparison
        if ($result) {
            usort($result, function($a, $b) {
                return $this->compareVersions($b->label, $a->label); // Reverse order for DESC
            });
        }
        
        $obj->view('json', array('msg' => $result));
    }

    /**
     * Get homebrew outdated count for widget
     *
     **/
    public function get_outdated_count()
    {
        $obj = new View();

        if (! $this->authorized()) {
            $obj->view('json', array('msg' => 'Not authorized'));
            return;
        }

        $sql = "SELECT 
                    SUM(CASE WHEN homebrew_needs_update = 1 THEN 1 ELSE 0 END) as needs_update,
                    SUM(CASE WHEN homebrew_needs_update = 0 THEN 1 ELSE 0 END) as up_to_date
                FROM homebrew_info 
                LEFT JOIN reportdata USING (serial_number)
                ".get_machine_group_filter()."
                AND homebrew_needs_update IS NOT NULL
                AND homebrew_version IS NOT NULL
                AND homebrew_version != ''";

        $queryobj = new Homebrew_info_model();
        $result = $queryobj->query($sql);
        
        // Format for YAML button widget (following MunkiReport pattern)
        $out = [];
        if ($result && isset($result[0])) {
            $data = $result[0];
            foreach($data as $label => $value){
                if ($value > 0) {
                    $out[] = ['label' => $label, 'count' => intval($value)];
                }
            }
        }
        
        $obj->view('json', array('msg' => $out));
    }

    /**
     * Get outdated packages count for widget
     *
     **/
    public function get_outdated_packages_count()
    {
        $obj = new View();

        if (! $this->authorized()) {
            $obj->view('json', array('msg' => 'Not authorized'));
            return;
        }

        $sql = "SELECT 
                    SUM(CASE WHEN homebrew_outdated_count = 0 THEN 1 ELSE 0 END) as no_outdated,
                    SUM(CASE WHEN homebrew_outdated_count > 0 AND homebrew_outdated_count <= 5 THEN 1 ELSE 0 END) as some_outdated,
                    SUM(CASE WHEN homebrew_outdated_count > 5 THEN 1 ELSE 0 END) as many_outdated
                FROM homebrew_info 
                WHERE homebrew_outdated_count IS NOT NULL";

        $queryobj = new Homebrew_info_model();
        $result = $queryobj->query($sql);
        
        // Format for YAML button widget
        $data = array(
            'no_outdated' => $result[0]['no_outdated'],
            'some_outdated' => $result[0]['some_outdated'],
            'many_outdated' => $result[0]['many_outdated']
        );
        
        $obj->view('json', array('msg' => $data));
    }

    /**
     * Get outdated packages yes/no for widget
     *
     **/
    public function get_outdated_packages_yes_no()
    {
        $obj = new View();

        if (! $this->authorized()) {
            $obj->view('json', array('msg' => 'Not authorized'));
            return;
        }

        $sql = "SELECT 
                    SUM(CASE WHEN homebrew_outdated_count = 0 THEN 1 ELSE 0 END) as no,
                    SUM(CASE WHEN homebrew_outdated_count > 0 THEN 1 ELSE 0 END) as yes
                FROM homebrew_info 
                LEFT JOIN reportdata USING (serial_number)
                ".get_machine_group_filter()."
                AND homebrew_outdated_count IS NOT NULL
                AND homebrew_version IS NOT NULL
                AND homebrew_version != ''";

        $queryobj = new Homebrew_info_model();
        $result = $queryobj->query($sql);
        
        // Format for YAML button widget (following MunkiReport pattern)
        $out = [];
        if ($result && isset($result[0])) {
            $data = $result[0];
            foreach($data as $label => $value){
                if ($value > 0) {
                    $out[] = ['label' => $label, 'count' => intval($value)];
                }
            }
        }
        
        $obj->view('json', array('msg' => $out));
    }
} // END class Homebrew_info_controller
