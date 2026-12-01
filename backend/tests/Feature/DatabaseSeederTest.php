<?php

namespace Tests\Feature;

use App\Models\User;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Support\Facades\Hash;
use Tests\TestCase;

class DatabaseSeederTest extends TestCase
{
    use RefreshDatabase;

    public function test_admin_password_is_seeded_from_gym_admin_password(): void
    {
        config(['database.default' => 'sqlite']);

        $this->artisan('db:seed', ['--force' => true, '--class' => 'DatabaseSeeder']);

        $admin = User::query()->where('email', 'admin@gymfamilly.id')->firstOrFail();
        $this->assertTrue(Hash::check('GYM_ADMIN_PASSWORD-test-value', $admin->password));
        $this->assertSame('admin', $admin->role);
    }
}
