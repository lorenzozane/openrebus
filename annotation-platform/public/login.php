<?php
session_start();

// Check if already logged in
if (isset($_SESSION['authenticated']) && $_SESSION['authenticated'] === true) {
    header('Location: index.php');
    exit;
}

$error = '';

// Process login attempt
if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $password = getenv('OPENREBUS_PASSWORD');
    $username = trim($_POST['username'] ?? '');
    if (!$password) {
        $error = 'Set OPENREBUS_PASSWORD on the server before signing in.';
    } elseif ($username !== '' && hash_equals($password, $_POST['password'] ?? '')) {
        session_regenerate_id(true);
        $_SESSION['authenticated'] = true;
        $_SESSION['user'] = $username;
        header('Location: index.php');
        exit;
    } else {
        $error = 'Invalid credentials';
    }
}
?>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Login - Rebus Annotation Tool</title>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css">
    <link rel="stylesheet" href="styles.css">
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }

        html, body {
            height: 100%;
            width: 100%;
        }

        h1 {
            font-size: 45px;
        }

        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background-color: #121212;
            color: #e0e0e0;
            display: flex;
            flex-direction: column;
        }


        .main-content {
            flex: 1;
            display: flex;
            justify-content: center;
            align-items: flex-start; /* Change from center to flex-start */
            width: 100%;
            padding: 80px 20px 20px;
        }

        .login-container {
            background-color: #262626;
            border-radius: 8px;
            box-shadow: 0 4px 16px rgba(0, 0, 0, 0.3);
            width: 100%;
            max-width: 400px;
            padding: 30px;
        }

        .login-title {
            text-align: center;
            color: #03dac6;
            font-size: 24px;
            margin-bottom: 25px;
        }

        .login-icon {
            text-align: center;
            margin-bottom: 20px;
        }

        .login-icon i {
            font-size: 48px;
            color: #03dac6;
        }

        .form-group {
            margin-bottom: 20px;
        }

        label {
            display: block;
            margin-bottom: 8px;
            color: #e0e0e0;
            font-weight: 500;
        }

        input[type="text"],
        input[type="password"] {
            width: 100%;
            padding: 12px 15px;
            border: 1px solid #444;
            border-radius: 4px;
            background-color: #333;
            color: #e0e0e0;
            font-size: 16px;
            transition: border-color 0.3s;
        }

        input[type="text"]:focus,
        input[type="password"]:focus {
            border-color: #03dac6;
            outline: none;
            box-shadow: 0 0 0 2px rgba(3, 218, 198, 0.2);
        }

        .login-button {
            width: 100%;
            padding: 12px;
            background-color: #03dac6;
            color: #121212;
            border: none;
            border-radius: 4px;
            font-size: 16px;
            font-weight: bold;
            cursor: pointer;
            transition: background-color 0.3s;
            margin-top: 10px;
            display: flex;
            align-items: center;
            justify-content: center;
        }

        .login-button:hover {
            background-color: #00bfa5;
        }

        .login-button i {
            margin-right: 8px;
        }

        .error-message {
            background-color: #cf6679;
            color: #fff;
            padding: 12px 15px;
            border-radius: 4px;
            margin-bottom: 20px;
            text-align: center;
            font-weight: 500;
            display: flex;
            align-items: center;
            justify-content: center;
        }

        .error-icon {
            margin-right: 10px;
            font-size: 18px;
        }

        @media (max-width: 480px) {
            .login-container {
                padding: 20px;
            }

            h1 {
                font-size: 24px;
            }

            .login-title {
                font-size: 20px;
            }
        }
    </style>
</head>
<body>
<h1 style="margin-top:20px;">Open Rebus</h1>

    <div class="main-content">
        <div class="login-container">
            <div class="login-icon">
                <i class="fas fa-user-lock"></i>
            </div>

            <h2 class="login-title">Login</h2>

            <?php if ($error): ?>
                <div class="error-message">
                    <i class="fas fa-exclamation-circle error-icon"></i>
                    <?php echo $error; ?>
                </div>
            <?php endif; ?>

            <form method="post">
                <div class="form-group">
                    <label for="username"><i class="fas fa-user"></i> Username:</label>
                    <input type="text" id="username" name="username" required autocomplete="username">
                </div>

                <div class="form-group">
                    <label for="password"><i class="fas fa-lock"></i> Password:</label>
                    <input type="password" id="password" name="password" required autocomplete="current-password">
                </div>

                <button type="submit" class="login-button">
                    <i class="fas fa-sign-in-alt"></i> Login
                </button>
            </form>
        </div>
    </div>
</body>
</html>
