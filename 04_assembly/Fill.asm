//	Blacken entire screen when key is pressed, Clear to white when no key is pressed

//	MAIN	
//	if key pressed goto BLACKEN
// 	BLACKEN
//	addr = SCREEN
//	n = 8192
//	i = 1
//	LOOP
//		if i > n goto MAIN
//		if key pressed goto BlACKEN
//		else goto CLEAR 

//		BLACKEN
//		color = -1
//		ClEAR 
//		color = 0
//		RAM[addr] = color
//		addr++
//		i++
//		goto LOOP

(MAIN)
	@SCREEN
	D=A
	@addr
	M=D
	
	@8192
	D=A
	@n
	M=D

	@i
	M=1

(LOOP)
	@i
	D=M
	@n
	D=D-M
	@MAIN
	D;JGT
		
	@KBD
	D=M
	@BLACKEN
	D;JNE
	@CLEAR
	D;JEQ
	
	(BLACKEN)
	@color
	M=-1
	@DRAW
	0;JMP
	
	(CLEAR)
	@color
	M=0
	@DRAW
	0;JMP
	
	(DRAW)
	@color
	D=M
	@addr
	A=M
	M=D
	
	@addr
	M=M+1
	
	@i
	M=M+1
	
	@LOOP
	0;JMP