import bcrypt

hashed = input("Enter hash: ")
print(bcrypt.checkpw(b'password123', hashed.encode()))