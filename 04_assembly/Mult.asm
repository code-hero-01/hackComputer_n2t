// Multiply R0 & R1 and store the result in R2
// R0, R1
// i = 0
// product = 0
// LOOP
// 	if i > R1 goto End
// 	product = product + R0
// 	i++
//	goto LOOP
// END

	@R2 // product
	M=0
	
	@i
	M=1
	
(LOOP)
	@i
	D=M
	@R1
	D=D-M
	@END
	D;JGT

	@R0
	D=M
	@R2
	M=D+M
	
	@i
	M=M+1
	
	@LOOP
	0;JMP
	
(END)
	@END
	0;JMP
	
	
	
