nextflow.enable.dsl=2
process SAY {
  input:
  val message
  output:
  path "hello.txt"
  script:
  """
  echo "${message}" > hello.txt
  """
}
workflow {
  SAY(params.message)
}
